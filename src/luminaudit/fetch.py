"""Fetch one URL, following redirects by hand so every hop is recorded."""

from __future__ import annotations

import gzip
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from urllib.parse import quote, urldefrag, urljoin, urlsplit

USER_AGENT = "luminaudit/0.1 (+https://github.com/PRATKIG/luminaudit)"
MAX_BYTES = 5 * 1024 * 1024
MAX_HOPS = 10


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


_opener = urllib.request.build_opener(_NoRedirect)


@dataclass
class Reply:
    url: str  # where the request ended up
    status: int  # 0 when there was no response
    ms: int = 0
    hops: list[str] = field(default_factory=list)
    loop: bool = False
    content_type: str = ""
    robots: str = ""
    html: str = ""


def normalise(url: str) -> str:
    parts = urlsplit(urldefrag(url.strip())[0])
    path = quote(parts.path or "/", safe="/%:@!$&'()*+,;=~-._")
    query = "?" + quote(parts.query, safe="/%:@!$&'()*+,;=~-._?") if parts.query else ""
    return f"{parts.scheme.lower()}://{parts.netloc.lower()}{path}{query}"


def fetch(url: str, timeout: float = 15) -> Reply:
    hops: list[str] = []
    current = url
    while True:
        started = time.perf_counter()
        request = urllib.request.Request(current, headers={"User-Agent": USER_AGENT, "Accept-Encoding": "gzip"})
        try:
            try:
                reply = _opener.open(request, timeout=timeout)
            except urllib.error.HTTPError as error:
                reply = error
            with reply:
                location = reply.headers.get("Location")
                if reply.status in {301, 302, 303, 307, 308} and location:
                    hops.append(current)
                    current = normalise(urljoin(current, location))
                    if current in hops or len(hops) > MAX_HOPS:
                        return Reply(current, reply.status, hops=hops, loop=True)
                    continue
                kind = reply.headers.get_content_type()
                body = reply.read(MAX_BYTES) if kind == "text/html" else b""
                ms = round((time.perf_counter() - started) * 1000)
                if reply.headers.get("Content-Encoding") == "gzip" and body:
                    body = gzip.decompress(body)
                charset = reply.headers.get_content_charset() or "utf-8"
                try:
                    html = body.decode(charset, errors="replace")
                except LookupError:
                    html = body.decode("utf-8", errors="replace")
                return Reply(current, reply.status, ms, hops, False, kind, reply.headers.get("X-Robots-Tag", ""), html)
        except (OSError, EOFError, ValueError):
            return Reply(current, 0, hops=hops)
