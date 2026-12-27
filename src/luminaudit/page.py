"""What the audit records about each page."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from html.parser import HTMLParser
from urllib.parse import urljoin

from .fetch import Reply, normalise


@dataclass
class Page:
    url: str
    status: int
    ms: int = 0
    depth: int | None = 0  # clicks from the start page; None if only the sitemap lists it
    hops: list[str] = field(default_factory=list)
    final: str = ""  # where a redirect leads
    loop: bool = False
    is_html: bool = False
    title: str = ""
    description: str = ""
    h1s: int = 0
    canonical: str = ""
    noindex: bool = False
    words: int = 0
    images_without_alt: int = 0
    links: set[str] = field(default_factory=set)
    in_sitemap: bool = False
    linked_from: set[str] = field(default_factory=set)

    @property
    def ok(self) -> bool:
        """An HTML page that answers directly. Redirects are judged at their target."""
        return self.status == 200 and self.is_html and not self.hops


class _Reader(HTMLParser):
    def __init__(self, page: Page, base: str):
        super().__init__(convert_charrefs=True)
        self.page, self.base = page, base
        self.hidden = 0
        self.title: list[str] | None = None
        self.text: list[str] = []

    def handle_starttag(self, tag, attrs):
        a = {k: v or "" for k, v in attrs}
        page = self.page
        if tag in {"script", "style", "noscript", "template"}:
            self.hidden += 1
        elif tag == "title" and not page.title:
            self.title = []
        elif tag == "base" and a.get("href"):
            self.base = urljoin(self.base, a["href"])
        elif tag == "h1":
            page.h1s += 1
        elif tag == "img" and "alt" not in a:
            page.images_without_alt += 1
        elif tag == "meta":
            name = a.get("name", "").lower()
            if name == "description":
                page.description = " ".join(a.get("content", "").split())
            elif name in {"robots", "googlebot"}:
                page.noindex |= _blocks(a.get("content", ""))
        elif tag == "link" and "canonical" in a.get("rel", "").lower().split() and a.get("href"):
            page.canonical = normalise(urljoin(self.base, a["href"]))
        elif tag == "a" and a.get("href"):
            try:
                target = urljoin(self.base, a["href"].strip())
                if target.startswith(("http://", "https://")):
                    page.links.add(normalise(target))
            except ValueError:
                pass

    def handle_endtag(self, tag):
        if tag in {"script", "style", "noscript", "template"}:
            self.hidden = max(0, self.hidden - 1)
        elif tag == "title" and self.title is not None:
            self.page.title, self.title = " ".join("".join(self.title).split()), None

    def handle_data(self, data):
        if self.title is not None:
            self.title.append(data)
        elif not self.hidden:
            self.text.append(data)


def _blocks(directives: str) -> bool:
    return bool(re.search(r"\b(noindex|none)\b", directives.lower()))


def build(url: str, reply: Reply, depth: int | None) -> Page:
    page = Page(url, reply.status, reply.ms, depth, reply.hops, reply.url, reply.loop,
                reply.content_type == "text/html")
    if page.ok:
        page.noindex = _blocks(reply.robots)
        reader = _Reader(page, reply.url)
        reader.feed(reply.html)
        reader.close()
        page.words = len(" ".join(reader.text).split())
    return page
