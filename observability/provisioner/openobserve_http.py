"""Zero-dependency HTTP transport port, shared enums, and stdlib urllib adapter for OpenObserve."""

from __future__ import annotations

import base64
import json
import os
from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol
from urllib.error import HTTPError
from urllib.parse import quote, urlencode, urlparse
from urllib.request import Request, urlopen

_ALLOWED_URL_SCHEMES = frozenset({"http", "https"})
_LOCAL_DEV_HOSTS = frozenset({"127.0.0.1", "localhost", "::1"})

_ENV_OPENOBSERVE_URL = "OPENOBSERVE_URL"
_ENV_OPENOBSERVE_ORG = "OPENOBSERVE_ORG"
_ENV_OPENOBSERVE_USER = "ZO_ROOT_USER_EMAIL"
_ENV_OPENOBSERVE_PASSWORD = "ZO_ROOT_USER_PASSWORD"

_DEFAULT_OPENOBSERVE_URL = "http://127.0.0.1:5080"
_DEFAULT_OPENOBSERVE_ORG = "default"
_DEFAULT_OPENOBSERVE_USER = "root@integrena.local"
_DEFAULT_OPENOBSERVE_PASSWORD = "integrena_local"
_HTTP_TIMEOUT_SECONDS = 15.0


class ProvisionAction(StrEnum):
    """Idempotent reconciliation action taken for an OpenObserve resource."""

    CREATED = "created"
    UPDATED = "updated"
    SKIPPED = "skipped"


class StreamType(StrEnum):
    """Supported OpenObserve telemetry stream types."""

    LOGS = "logs"
    METRICS = "metrics"
    TRACES = "traces"


def encode_path_segment(segment: str) -> str:
    """Percent-encode a dynamic URL path segment safely."""
    return quote(segment, safe="")


@dataclass(frozen=True)
class OpenObserveConnectionConfig:
    """Typed connection configuration for OpenObserve provisioning."""

    base_url: str
    org: str
    username: str
    password: str

    @classmethod
    def from_env(cls, environ: Mapping[str, str] | None = None) -> OpenObserveConnectionConfig:
        env = os.environ if environ is None else environ
        base_url = (env.get(_ENV_OPENOBSERVE_URL) or _DEFAULT_OPENOBSERVE_URL).rstrip("/")
        host = (urlparse(base_url).hostname or "").lower()
        is_local = host in _LOCAL_DEV_HOSTS

        raw_user = (env.get(_ENV_OPENOBSERVE_USER) or "").strip()
        raw_password = env.get(_ENV_OPENOBSERVE_PASSWORD) or ""
        if not is_local and (not raw_user or not raw_password):
            raise ValueError(
                "ZO_ROOT_USER_EMAIL and ZO_ROOT_USER_PASSWORD are required for non-local OpenObserve endpoints."
            )

        return cls(
            base_url=base_url,
            org=(env.get(_ENV_OPENOBSERVE_ORG) or _DEFAULT_OPENOBSERVE_ORG).strip(),
            username=raw_user or _DEFAULT_OPENOBSERVE_USER,
            password=raw_password or _DEFAULT_OPENOBSERVE_PASSWORD,
        )

    def encoded_org(self) -> str:
        return encode_path_segment(self.org)

    def auth_header(self) -> str:
        raw = f"{self.username}:{self.password}".encode()
        return f"Basic {base64.b64encode(raw).decode('ascii')}"

    def default_headers(self) -> dict[str, str]:
        return {
            "Authorization": self.auth_header(),
            "Content-Type": "application/json",
        }


@dataclass(frozen=True)
class HttpResponse:
    """Typed HTTP response returned by an OpenObserveHttpTransport."""

    status_code: int
    body: object


class OpenObserveHttpError(RuntimeError):
    """Raised when OpenObserve returns a non-2xx HTTP response."""

    def __init__(self, method: str, url: str, status_code: int, detail: str) -> None:
        super().__init__(f"{method} {url} failed with HTTP {status_code}: {detail}")
        self.status_code = status_code


class OpenObserveHttpTransport(Protocol):
    """Outbound HTTP port enabling zero-dependency runtime and in-memory Layer-1 tests."""

    def request(
        self,
        method: str,
        url: str,
        *,
        headers: Mapping[str, str],
        params: Mapping[str, str] | None = None,
        json_body: object | None = None,
    ) -> HttpResponse: ...


class UrllibOpenObserveTransport:
    """Stdlib urllib.request HTTP adapter (works in stock python:3.13-slim & air-gapped cells)."""

    def __init__(self, *, timeout_seconds: float = _HTTP_TIMEOUT_SECONDS) -> None:
        self._timeout_seconds = timeout_seconds

    def request(
        self,
        method: str,
        url: str,
        *,
        headers: Mapping[str, str],
        params: Mapping[str, str] | None = None,
        json_body: object | None = None,
    ) -> HttpResponse:
        parsed_scheme = urlparse(url).scheme.lower()
        if parsed_scheme not in _ALLOWED_URL_SCHEMES:
            raise ValueError(f"Unsupported OpenObserve URL scheme {parsed_scheme!r}; only http/https allowed.")
        full_url = f"{url}?{urlencode(params)}" if params else url
        data = json.dumps(json_body).encode("utf-8") if json_body is not None else None
        req = Request(full_url, data=data, headers=dict(headers), method=method)
        try:
            with urlopen(req, timeout=self._timeout_seconds) as resp:
                raw = resp.read().decode("utf-8")
                parsed: object = json.loads(raw) if raw.strip() else {}
                return HttpResponse(status_code=int(resp.status), body=parsed)
        except HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            try:
                parsed_err: object = json.loads(detail) if detail.strip() else detail
            except json.JSONDecodeError:
                parsed_err = detail
            return HttpResponse(status_code=int(exc.code), body=parsed_err)


def raise_for_status(method: str, url: str, response: HttpResponse) -> None:
    """Raise OpenObserveHttpError if status_code is outside 200..299."""
    if not (200 <= response.status_code < 300):
        raise OpenObserveHttpError(method, url, response.status_code, str(response.body))
