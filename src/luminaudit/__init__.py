"""Crawl a website and report what is broken."""

from .crawl import Crawl, crawl
from .issues import Issue, find_issues
from .page import Page

__version__ = "0.1.0"
__all__ = ["Crawl", "Issue", "Page", "crawl", "find_issues"]
