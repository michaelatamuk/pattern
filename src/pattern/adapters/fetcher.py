"""Single-page fetcher for a user-pasted problem URL.

Not an agent tool. It resolves the host, rejects private/loopback/link-local/metadata
addresses, pins the validated address for the connection, revalidates every redirect,
strips credentials, and caps size, time and content type. It never crawls.
"""

from __future__ import annotations

import http.client
import socket
import ssl
from dataclasses import dataclass
from html.parser import HTMLParser
from typing import Any
from urllib.parse import urljoin, urlsplit

from ..domain.errors import Unavailable, Validation
from ..domain.urls import is_forbidden_ip, validate_url

MAX_BYTES = 1_500_000
TIMEOUT_SECONDS = 10
MAX_REDIRECTS = 3
ALLOWED_TYPES = ("text/html", "text/plain", "text/markdown", "application/xhtml+xml")


@dataclass
class Page:
    url: str
    title: str
    text: str
    content_type: str
    bytes_read: int

    def as_dict(self) -> dict[str, Any]:
        return {
            "url": self.url,
            "title": self.title,
            "text": self.text,
            "content_type": self.content_type,
            "bytes_read": self.bytes_read,
        }


class _TextExtractor(HTMLParser):
    SKIP = {"script", "style", "noscript", "svg", "head", "template"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.title = ""
        self._skip = 0
        self._in_title = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in self.SKIP:
            self._skip += 1
        if tag == "title":
            self._in_title = True
        if tag in {"p", "div", "br", "li", "h1", "h2", "h3", "h4", "pre", "section", "tr"}:
            self.parts.append("\n")

    def handle_endtag(self, tag: str) -> None:
        if tag in self.SKIP and self._skip:
            self._skip -= 1
        if tag == "title":
            self._in_title = False

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self.title += data
            return
        if not self._skip:
            self.parts.append(data)

    def text(self) -> str:
        lines = [" ".join(line.split()) for line in "".join(self.parts).splitlines()]
        return "\n".join(line for line in lines if line)


def _resolve(host: str, port: int) -> list[str]:
    try:
        infos = socket.getaddrinfo(host, port, proto=socket.IPPROTO_TCP)
    except socket.gaierror as exc:
        raise Unavailable(f"Could not resolve {host}: {exc}") from exc
    addresses = []
    for info in infos:
        address = str(info[4][0])
        if address not in addresses:
            addresses.append(address)
    if not addresses:
        raise Unavailable(f"Could not resolve {host}")
    for address in addresses:
        if is_forbidden_ip(address):
            raise Validation("That URL resolves to a private or reserved address.")
    return addresses


class _PinnedHTTPConnection(http.client.HTTPConnection):
    def __init__(self, host: str, ip: str, port: int, timeout: float) -> None:
        super().__init__(host, port, timeout=timeout)
        self._ip = ip

    def connect(self) -> None:
        self.sock = socket.create_connection((self._ip, self.port), self.timeout)


class _PinnedHTTPSConnection(http.client.HTTPSConnection):
    def __init__(self, host: str, ip: str, port: int, timeout: float) -> None:
        self._ssl_context = ssl.create_default_context()
        super().__init__(host, port, timeout=timeout, context=self._ssl_context)
        self._ip = ip

    def connect(self) -> None:
        sock = socket.create_connection((self._ip, self.port), self.timeout)
        self.sock = self._ssl_context.wrap_socket(sock, server_hostname=self.host)


class Fetcher:
    def __init__(self, timeout: float = TIMEOUT_SECONDS, max_bytes: int = MAX_BYTES) -> None:
        self.timeout = timeout
        self.max_bytes = max_bytes
        self.redirects: list[str] = []

    def validate_target(self, url: str) -> tuple[str, str, int]:
        clean = validate_url(url)
        parts = urlsplit(clean)
        host = parts.hostname or ""
        port = parts.port or (443 if parts.scheme == "https" else 80)
        addresses = _resolve(host, port)
        return clean, addresses[0], port

    def fetch(self, url: str) -> Page:
        current = url
        for _ in range(MAX_REDIRECTS + 1):
            clean, ip, port = self.validate_target(current)
            parts = urlsplit(clean)
            path = parts.path or "/"
            if parts.query:
                path += "?" + parts.query
            if parts.scheme == "https":
                conn: http.client.HTTPConnection = _PinnedHTTPSConnection(
                    parts.hostname or "", ip, port, self.timeout
                )
            else:
                conn = _PinnedHTTPConnection(parts.hostname or "", ip, port, self.timeout)
            try:
                conn.request(
                    "GET",
                    path,
                    headers={
                        "Host": parts.netloc,
                        "User-Agent": "Pattern/0.1 (personal interview prep; single page fetch)",
                        "Accept": "text/html,text/plain;q=0.9",
                        "Accept-Language": "en",
                        "Connection": "close",
                    },
                )
                response = conn.getresponse()
                if response.status in {301, 302, 303, 307, 308}:
                    location = response.getheader("location") or ""
                    if not location:
                        raise Unavailable("The redirect had no location.")
                    current = urljoin(current, location)
                    self.redirects.append(current)
                    continue
                if response.status != 200:
                    raise Unavailable(f"The page returned HTTP {response.status}.")
                content_type = (response.getheader("content-type") or "").split(";")[0].strip().lower()
                if content_type and not any(content_type.startswith(item) for item in ALLOWED_TYPES):
                    raise Validation(f"Unsupported content type: {content_type}")
                raw = response.read(self.max_bytes + 1)
                if len(raw) > self.max_bytes:
                    raise Validation("The page is too large to import.")
                charset = "utf-8"
                body = raw.decode(charset, "replace")
                if content_type in {"text/plain", "text/markdown"}:
                    return Page(clean, "", body.strip(), content_type, len(raw))
                parser = _TextExtractor()
                parser.feed(body)
                return Page(clean, parser.title.strip(), parser.text(), content_type, len(raw))
            finally:
                conn.close()
        raise Unavailable("Too many redirects.")
