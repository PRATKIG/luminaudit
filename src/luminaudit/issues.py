"""The rules. Each takes the whole crawl and yields the pages that break it."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Iterator
from dataclasses import dataclass

from .crawl import Crawl
from .page import Page

CRITICAL, WARNING, INFO = "critical", "warning", "info"
SLOW_MS, THIN_WORDS, DEEP = 1500, 100, 3

Hits = Iterator[tuple[Page, str]]
RULES: list[tuple[str, str, str, str, Callable[[Crawl], Hits]]] = []


@dataclass
class Issue:
    id: str
    severity: str
    title: str
    fix: str
    pages: list[tuple[str, str]]  # URL and detail


def rule(id: str, severity: str, title: str, fix: str):
    def register(function: Callable[[Crawl], Hits]):
        RULES.append((id, severity, title, fix, function))
        return function

    return register


def _indexable(crawl: Crawl) -> list[Page]:
    return [p for p in crawl.pages.values() if p.ok and not p.noindex and p.canonical in ("", p.url)]


def _sources(page: Page) -> str:
    links = sorted(page.linked_from)
    more = f" and {len(links) - 1} more" if len(links) > 1 else ""
    return f"linked from {links[0]}{more}" if links else "listed in the sitemap" if page.in_sitemap else ""


@rule("server-error", CRITICAL, "Page fails to load", "Fix the server error or timeout.")
def server_error(crawl: Crawl) -> Hits:
    for p in crawl.pages.values():
        if p.status >= 500 or not p.status:
            yield p, f"{p.status or 'no response'}, {_sources(p)}".rstrip(", ")


@rule("broken-link", CRITICAL, "Link to a missing page", "Update the link, or redirect the old URL.")
def broken_link(crawl: Crawl) -> Hits:
    for p in crawl.pages.values():
        if 400 <= p.status < 500 and not p.hops:
            yield p, f"{p.status}, {_sources(p)}".rstrip(", ")


@rule("redirect-loop", CRITICAL, "Redirect never ends", "Point the redirect at a page that loads.")
def redirect_loop(crawl: Crawl) -> Hits:
    for p in crawl.pages.values():
        if p.loop:
            yield p, _sources(p)


@rule("redirect-chain", WARNING, "Several redirects in a row", "Redirect straight to the final URL.")
def redirect_chain(crawl: Crawl) -> Hits:
    for p in crawl.pages.values():
        if len(p.hops) > 1 and not p.loop:
            yield p, f"{len(p.hops)} hops to {p.final}"


@rule("sitemap-noindex", WARNING, "Sitemap lists a noindex page", "Remove it from the sitemap, or drop noindex.")
def sitemap_noindex(crawl: Crawl) -> Hits:
    for p in crawl.pages.values():
        if p.in_sitemap and p.ok and p.noindex:
            yield p, ""


@rule("orphan", WARNING, "In the sitemap but linked from nowhere", "Link to it from a related page.")
def orphan(crawl: Crawl) -> Hits:
    for p in crawl.pages.values():
        if p.ok and p.depth is None and not p.linked_from:
            yield p, ""


@rule("missing-title", WARNING, "No title", "Add a unique title.")
def missing_title(crawl: Crawl) -> Hits:
    for p in _indexable(crawl):
        if not p.title:
            yield p, ""


@rule("duplicate-title", WARNING, "Same title on several pages", "Give each page its own title.")
def duplicate_title(crawl: Crawl) -> Hits:
    groups: dict[str, list[Page]] = defaultdict(list)
    for p in _indexable(crawl):
        if p.title:
            groups[p.title.lower()].append(p)
    for group in groups.values():
        if len(group) > 1:
            for p in group:
                yield p, f'"{p.title}"'


@rule("missing-h1", WARNING, "No H1", "Add one H1 that states the topic.")
def missing_h1(crawl: Crawl) -> Hits:
    for p in _indexable(crawl):
        if not p.h1s:
            yield p, ""


@rule("slow", WARNING, "Slow response", "Cache the page or speed up the server.")
def slow(crawl: Crawl) -> Hits:
    for p in crawl.pages.values():
        if p.ok and p.ms > SLOW_MS:
            yield p, f"{p.ms} ms"


@rule("missing-alt", WARNING, "Images without alt text", 'Describe each image, or use alt="" if decorative.')
def missing_alt(crawl: Crawl) -> Hits:
    for p in crawl.pages.values():
        if p.ok and p.images_without_alt:
            yield p, f"{p.images_without_alt} images"


@rule("missing-description", INFO, "No meta description", "Write one that says what the page offers.")
def missing_description(crawl: Crawl) -> Hits:
    for p in _indexable(crawl):
        if not p.description:
            yield p, ""


@rule("thin", INFO, "Very little text", "Add substance, merge the page, or leave it if short is right.")
def thin(crawl: Crawl) -> Hits:
    for p in _indexable(crawl):
        if p.words < THIN_WORDS:
            yield p, f"{p.words} words"


@rule("deep", INFO, "Many clicks from the start page", "Link to it from a page closer to the start.")
def deep(crawl: Crawl) -> Hits:
    for p in crawl.pages.values():
        if p.ok and p.depth is not None and p.depth > DEEP:
            yield p, f"{p.depth} clicks"


def find_issues(crawl: Crawl) -> list[Issue]:
    found = []
    for id, severity, title, fix, function in RULES:
        pages = [(page.url, detail) for page, detail in function(crawl)]
        if pages:
            found.append(Issue(id, severity, title, fix, sorted(pages)))
    return found
