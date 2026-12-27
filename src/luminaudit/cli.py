from __future__ import annotations

import argparse
import json
import sys
from dataclasses import asdict

from . import __version__, crawl, find_issues

LEVELS = ("critical", "warning", "info")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="luminaudit", description="Crawl a website and report what is broken.")
    parser.add_argument("url")
    parser.add_argument("--limit", type=int, default=200, help="most pages to crawl (default 200)")
    parser.add_argument("--workers", type=int, default=4, help="requests at a time (default 4)")
    parser.add_argument("--top", type=int, default=5, help="pages to list per issue (default 5)")
    parser.add_argument("--fail-on", choices=LEVELS, help="exit with 1 if an issue this serious is found; for CI")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--version", action="version", version=__version__)
    args = parser.parse_args(argv)
    if not args.url.startswith(("http://", "https://")):
        parser.error("the URL must start with http:// or https://")

    result = crawl(args.url, limit=args.limit, workers=args.workers)
    if not any(p.status for p in result.pages.values()):
        reason = "robots.txt blocks it" if result.blocked else "no response"
        print(f"luminaudit: could not crawl {args.url}: {reason}", file=sys.stderr)
        return 1
    issues = find_issues(result)
    if args.json:
        print(json.dumps({
            "start": result.start, "truncated": result.truncated, "blocked": result.blocked,
            "issues": [asdict(i) for i in issues],
            "pages": [asdict(p) for p in result.pages.values()],
        }, indent=2, ensure_ascii=False, default=sorted))
    else:
        counts = ", ".join(f"{sum(len(i.pages) for i in issues if i.severity == s)} {s}" for s in LEVELS)
        print(f"{len(result.pages)} URLs crawled: {counts}")
        if result.blocked:
            print(f"{result.blocked} skipped because of robots.txt")
        if result.truncated:
            print(f"Stopped at the limit of {args.limit}. Orphan pages were not checked.")
        for issue in issues:
            print(f"\n{issue.severity.upper()}  {issue.title} ({len(issue.pages)})\n  {issue.fix}")
            for url, detail in issue.pages[:args.top]:
                print(f"  - {url}" + (f"  {detail}" if detail else ""))
            if len(issue.pages) > args.top:
                print(f"    and {len(issue.pages) - args.top} more")
    threshold = LEVELS.index(args.fail_on) if args.fail_on else -1
    return int(any(LEVELS.index(i.severity) <= threshold for i in issues))
