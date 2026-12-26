"""Shared in-memory HTTP transport test double for OpenObserve provisioner Layer-1 tests."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from urllib.parse import urlparse

from observability.provisioner.openobserve_http import HttpResponse

RequestHandler = Callable[[str, str, Mapping[str, str] | None, object | None], HttpResponse]


class FakeHttpTransport:
    """In-memory OpenObserveHttpTransport double for zero-network Layer-1 tests."""

    def __init__(self, handler: RequestHandler) -> None:
        self._handler = handler

    def request(
        self,
        method: str,
        url: str,
        *,
        headers: Mapping[str, str],
        params: Mapping[str, str] | None = None,
        json_body: object | None = None,
    ) -> HttpResponse:
        assert "Authorization" in headers
        return self._handler(method, urlparse(url).path, params, json_body)
