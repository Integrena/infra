"""Fail-closed secret and PII scrubbing primitives for air-gap diagnostic bundles."""

from __future__ import annotations

import re

REDACTED_MARKER = "[REDACTED]"

_SCRUB_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (
        re.compile(
            r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z0-9 ]*PRIVATE KEY-----",
            re.MULTILINE,
        ),
        REDACTED_MARKER,
    ),
    (
        re.compile(r"(?i)(bearer\s+)[A-Za-z0-9._~+/=-]{8,}"),
        r"\1" + REDACTED_MARKER,
    ),
    (
        re.compile(r"(?i)(basic\s+)[A-Za-z0-9+/=]{8,}"),
        r"\1" + REDACTED_MARKER,
    ),
    (
        re.compile(r"([a-zA-Z][a-zA-Z0-9+.-]*://[^/\s:@]+:)([^/\s@]+)(@)"),
        r"\1" + REDACTED_MARKER + r"\3",
    ),
    (
        re.compile(
            r"(?i)\b(password|passwd|secret|token|api[_-]?key|access[_-]?key|client[_-]?secret)"
            r"(\s*[:=]\s*['\"]?)([^\s'\",;}{]+)"
        ),
        r"\1\2" + REDACTED_MARKER,
    ),
    (
        re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
        REDACTED_MARKER,
    ),
    (
        re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b"),
        REDACTED_MARKER,
    ),
    (
        re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
        REDACTED_MARKER,
    ),
)


def scrub_text(value: str) -> str:
    """Remove private keys, bearer/basic tokens, URL credentials, secrets, JWTs, and emails."""
    scrubbed = value
    for pattern, replacement in _SCRUB_PATTERNS:
        scrubbed = pattern.sub(replacement, scrubbed)
    return scrubbed


def scrub_object(obj: object) -> object:
    """Recursively scrub all string values inside a JSON-compatible Python object."""
    if isinstance(obj, str):
        return scrub_text(obj)
    if isinstance(obj, list):
        return [scrub_object(item) for item in obj]
    if isinstance(obj, dict):
        return scrub_mapping(obj)
    return obj


def scrub_mapping(mapping: dict[str, object]) -> dict[str, object]:
    """Recursively scrub all values inside a string-keyed dictionary."""
    return {str(key): scrub_object(value) for key, value in mapping.items()}
