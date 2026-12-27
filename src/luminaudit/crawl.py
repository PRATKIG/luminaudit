"""Breadth-first crawl with a small worker pool."""

from __future__ import annotations

import re
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from urllib.parse import urljoin, urlsplit
from urllib.request import Request, urlopen
from urllib.robotparser import RobotFileParser

from .fetch import USER_AGENT, fetch, normalise
from .page import Page, build


@dataclass
class Crawl:
    start: str
    pages: dict[str, Page]
    truncated: bool  # the page limit stopped the crawl early
    blocked: int  # URLs skipped because of robots.txt


def _text(url: str, timeout: float) -> str:
    try:
        with urlopen(Request(url, headers={"User-Agent": USER_AGENT}), timeout=timeout) as reply:
            return reply.read(20 * 1024 * 1024).decode("utf-8", errors="replace")
    except (OSError, ValueError):
        return ""


def _sitemap(root: str, robots: RobotFileParser, timeout: float) -> set[str]:
    queue = list(robots.site_maps() or [urljoin(root, "/sitemap.xml")])
    pages: set[str] = set()
    for _ in range(2):  # a sitemap, or an index of sitemaps
        nested: list[str] = []
        for address in queue[:50]:
            text = _text(address, timeout)
            urls = [u.replace("&amp;", "&") for u in re.findall(r"<loc>\s*(.*?)\s*</loc>", text, re.S)]
            if "<sitemapindex" in text:
                nested.extend(urls)
            else:
                pages.update(normalise(u) for u in urls if u.startswith("http"))
        queue = nested
    return pages


def crawl(start: str, *, limit: int = 200, workers: int = 4, timeout: float = 15) -> Crawl:
    start = normalise(start)
    first = fetch(start, timeout)
    if first.status == 200:
        start = first.url  # example.com may live at www.example.com
    host = urlsplit(start).netloc
    robots = RobotFileParser()
    robots.parse(_text(urljoin(start, "/robots.txt"), timeout).splitlines())
    pages: dict[str, Page] = {}
    blocked: set[str] = set()
    truncated = False

    def visit(urls: list[str], depth: int | None) -> list[Page]:
        nonlocal truncated
        wanted = []
        for url in urls:
            if urlsplit(url).netloc != host or url in pages:
                continue
            if not robots.can_fetch(USER_AGENT, url):
                blocked.add(url)
                continue
            wanted.append(url)
        room = limit - len(pages)
        truncated |= len(wanted) > room
        wanted = wanted[:room]
        replies = pool.map(lambda url: fetch(url, timeout), wanted)
        batch = [build(url, reply, depth) for url, reply in zip(wanted, replies, strict=True)]
        pages.update((page.url, page) for page in batch)
        return batch

    with ThreadPoolExecutor(max_workers=workers) as pool:
        # One level at a time, so depth is always the shortest click path.
        level, depth = [start], 0
        while level and not truncated:
            batch = visit(level, depth)
            # A redirect's target is one of the pages found here, at the same depth.
            batch += visit(sorted({p.final for p in batch if p.hops and not p.loop}), depth)
            level = sorted({link for page in batch for link in page.links})
            depth += 1
        listed = _sitemap(start, robots, timeout)
        if not truncated:
            visit(sorted(listed), None)

    for page in pages.values():
        page.in_sitemap = page.url in listed
        for link in page.links:
            if link in pages and link != page.url:
                pages[link].linked_from.add(page.url)
    return Crawl(start, pages, truncated, len(blocked))
