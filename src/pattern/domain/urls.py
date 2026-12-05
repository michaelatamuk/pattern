"""URL safety for user-pasted problem pages.

This module is pure parsing. The adapter resolves DNS, pins the validated address,
revalidates every redirect and fetches the page; it is never an agent tool.
"""

from __future__ import annotations

import ipaddress
from urllib.parse import urlsplit, urlunsplit

from .errors import Validation

BLOCKED_HOSTS = {
    "localhost",
    "metadata.google.internal",
    "metadata.goog",
    "instance-data",
}


def is_forbidden_ip(value: str) -> bool:
    try:
        address = ipaddress.ip_address(value)
    except ValueError:
        return True
    return (
        address.is_private
        or address.is_loopback
        or address.is_link_local
        or address.is_multicast
        or address.is_reserved
        or address.is_unspecified
    )


def validate_url(url: str) -> str:
    text = (url or "").strip()
    if not text:
        raise Validation("A URL is required")
    if len(text) > 2048:
        raise Validation("The URL is too long")
    parts = urlsplit(text)
    if parts.scheme not in {"http", "https"}:
        raise Validation("Only http and https URLs are supported")
    if parts.username or parts.password:
        raise Validation("URLs with credentials are not allowed")
    host = (parts.hostname or "").lower().rstrip(".")
    if not host:
        raise Validation("The URL has no host")
    if host in BLOCKED_HOSTS or host.endswith(".localhost") or host.endswith(".local"):
        raise Validation("That host is not allowed")
    try:
        ipaddress.ip_address(host)
    except ValueError:
        pass
    else:
        if is_forbidden_ip(host):
            raise Validation("That address is not allowed")
    port = parts.port
    if port is not None and not (1 <= port <= 65535):
        raise Validation("Invalid port")
    path = parts.path or "/"
    return urlunsplit((parts.scheme, parts.netloc, path, parts.query, ""))


def redirect_allowed(original: str, target: str) -> str:
    """Validate a redirect target with the same rules as the original."""
    return validate_url(target)
