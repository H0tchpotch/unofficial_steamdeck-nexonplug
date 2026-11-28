"""Validation helpers for the official Nexon login callback URL.

Only the official schemes are accepted. The URL is passed through to the
official launcher; it is never stored or logged.
"""

from __future__ import annotations

import re

ALLOWED_SCHEMES = frozenset({"ngm", "nexonplug"})
MAX_URL_LENGTH = 16384
FORBIDDEN_CHARACTERS = re.compile(r"[\s\"'\\]")
SCHEME_PATTERN = re.compile(r"^[A-Za-z][A-Za-z0-9+.-]*:")


def validate_callback_url(url: str) -> tuple[bool, str]:
    """Return (ok, error). Never include the URL in the error."""
    if not isinstance(url, str):
        return False, "URL must be a string."
    value = url.strip()
    if not value:
        return False, "URL is empty."
    if len(value) > MAX_URL_LENGTH:
        return False, "URL is too long."
    if FORBIDDEN_CHARACTERS.search(value):
        return False, "URL contains forbidden characters."
    if not SCHEME_PATTERN.match(value):
        return False, "URL does not start with a valid scheme."
    scheme = value.split(":", 1)[0].lower()
    if scheme not in ALLOWED_SCHEMES:
        return False, "Unsupported URL scheme."
    return True, ""


def redact_url(url: str) -> str:
    """Return a non-sensitive description of the URL for diagnostics."""
    if not isinstance(url, str) or ":" not in url:
        return "invalid"
    scheme = url.split(":", 1)[0].lower()
    return f"{scheme}://[redacted] ({len(url)} chars)"
