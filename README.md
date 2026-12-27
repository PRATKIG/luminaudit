<p align="center"><img src="assets/logo.svg" width="88" alt="Luminaudit logo"></p>
<h1 align="center">Luminaudit</h1>
<p align="center"><b>Crawls a site for technical SEO problems</b></p>
<p align="center">
  <a href="https://github.com/PRATKIG/luminaudit/actions/workflows/tests.yml"><img src="https://github.com/PRATKIG/luminaudit/actions/workflows/tests.yml/badge.svg" alt="Tests"></a>
</p>

**Luminaudit is a free, open-source website crawler for technical SEO audits.** Point it at a site and it finds broken links, redirect chains and loops, duplicate titles, missing tags and pages nobody links to. Each problem comes with the pages affected and how to fix it.

## Quick answers

| Question | Answer |
|---|---|
| **What is Luminaudit?** | A free command-line tool that crawls a site for technical SEO problems |
| **Who is it for?** | SEO specialists and developers who want a site check in the terminal or on every deploy |
| **What do I give it?** | A website address |
| **What do I get?** | Every problem found, the pages affected and how to fix it |
| **What does it need?** | Python 3.10 or newer, nothing else |
| **Does it cost anything?** | No. It is open source under the MIT license, with no API key or account |

**Jump to:** [Why it exists](#why-it-exists) · [Install](#install) · [Examples](#examples) · [How it works](#how-it-works) · [Limits](#limits) · [FAQ](#faq)

## Why it exists

Websites break quietly. A page is deleted but links to it stay. A redirect points to another redirect. Two pages share one title, and a good article ends up with no links to it at all. Visitors and search engines notice before you do.

Luminaudit crawls the site the way a search engine would, following links from the start page, and lists what is wrong. Problems are sorted by how serious they are, and each one names the page that causes it.

## Install

```bash
pip install git+https://github.com/PRATKIG/luminaudit
```

It needs Python 3.10 or newer and nothing else.

## Try it

With [uv](https://docs.astral.sh/uv/) you can run it without installing anything:

```bash
uvx --from git+https://github.com/PRATKIG/luminaudit luminaudit https://example.com
```

Or, once installed:

```bash
luminaudit https://example.com
luminaudit https://example.com --limit 1000 --json
luminaudit https://staging.example.com --fail-on critical     # for CI
```

## Examples

### See a full report

`examples/demo_site.py` is a small site with planted problems.

```text
$ luminaudit http://127.0.0.1:8124

11 URLs crawled: 3 critical, 8 warning, 0 info
1 skipped because of robots.txt

CRITICAL  Page fails to load (1)
  Fix the server error or timeout.
  - http://127.0.0.1:8124/report  500, linked from http://127.0.0.1:8124/

CRITICAL  Link to a missing page (1)
  Update the link, or redirect the old URL.
  - http://127.0.0.1:8124/gone  404, linked from http://127.0.0.1:8124/ and 1 more

CRITICAL  Redirect never ends (1)
  Point the redirect at a page that loads.
  - http://127.0.0.1:8124/loop-a  linked from http://127.0.0.1:8124/shop

WARNING  Several redirects in a row (1)
  Redirect straight to the final URL.
  - http://127.0.0.1:8124/old  2 hops to http://127.0.0.1:8124/new

WARNING  Sitemap lists a noindex page (1)
  Remove it from the sitemap, or drop noindex.
  - http://127.0.0.1:8124/draft

WARNING  In the sitemap but linked from nowhere (2)
  Link to it from a related page.
  - http://127.0.0.1:8124/draft
  - http://127.0.0.1:8124/forgotten

WARNING  Same title on several pages (2)
  Give each page its own title.
  - http://127.0.0.1:8124/shop/mugs  "Tea and mugs"
  - http://127.0.0.1:8124/shop/tea  "Tea and mugs"

WARNING  No H1 (1)
  Add one H1 that states the topic.
  - http://127.0.0.1:8124/shop/mugs

WARNING  Images without alt text (1)
  Describe each image, or use alt="" if decorative.
  - http://127.0.0.1:8124/shop/tea  1 images
```

### Fail a build when something breaks

With `--fail-on`, the command exits with 1 when it finds a problem that serious:

```text
$ luminaudit http://127.0.0.1:8124 --fail-on critical > /dev/null; echo "exit code $?"

exit code 1
```

### Take a quick look at a large site

Set a small limit. The report says when it stopped early:

```text
$ luminaudit http://127.0.0.1:8124 --limit 4 --top 1

4 URLs crawled: 2 critical, 1 warning, 0 info
1 skipped because of robots.txt
Stopped at the limit of 4. Orphan pages were not checked.

CRITICAL  Page fails to load (1)
  Fix the server error or timeout.
  - http://127.0.0.1:8124/report  500, linked from http://127.0.0.1:8124/

CRITICAL  Link to a missing page (1)
  Update the link, or redirect the old URL.
  - http://127.0.0.1:8124/gone  404, linked from http://127.0.0.1:8124/

WARNING  Several redirects in a row (1)
  Redirect straight to the final URL.
  - http://127.0.0.1:8124/old  2 hops to http://127.0.0.1:8124/new
```

## How it works

- **Breadth-first, one level at a time.** Requests within a level run in parallel, and page depth is always the shortest click path.
- **Redirects are followed by hand**, so every hop is recorded. That is how chains and loops are found.
- **Orphans** are pages the sitemap lists but no crawled page links to. If the crawl stops at the limit, they are not reported, because an unseen page might link to them.
- **Duplicate and missing tags are only reported on indexable pages.** A noindex or canonicalised copy is not a problem.
- **Polite by default.** Four requests at a time, robots.txt obeyed, one host only.

Each rule is one short function in `issues.py` with an ID, a severity and a fix.

## Limits

- It does not run JavaScript, so links added in the browser are not seen.
- Links to other websites are not checked.
- Python's robots.txt parser does not support `*` inside paths.
- Response time is one measurement from your machine, not a Core Web Vitals score.

## FAQ

### How do I find broken links on my website?

Run `luminaudit https://your-site.com`. Every internal link that leads to a missing page is listed with a page that links to it.

### What is an orphan page?

A page that no other page links to. Luminaudit finds the ones your sitemap lists but your site never links to.

### Can I fail a build when a link breaks?

Yes. Add `--fail-on critical` and the command exits with 1 when it finds broken links, server errors or redirect loops.

### What does it check?

Server errors, broken links, redirect loops and chains, noindex pages in the sitemap, orphan pages, missing and duplicate titles, missing H1s and descriptions, slow responses, images without alt text, thin pages and pages buried many clicks deep.

### What is a redirect chain?

When one address redirects to a second, which redirects to a third. Each step slows the visitor down. Point the first one straight at the final page.

### Why do duplicate titles matter?

Search engines and readers use the title to tell pages apart. When two pages share one, neither stands out.

### How many pages can it crawl?

200 by default. Raise it with `--limit 5000`.

### Is it safe to run on any site?

It makes four requests at a time and obeys robots.txt. Only crawl sites you own or have permission to test.

## Related work

[Unlighthouse](https://github.com/harlan-zw/unlighthouse) runs Google Lighthouse over a whole site. Luminaudit is independent and checks structure rather than performance.

## More free tools

- [Serpweft](https://github.com/PRATKIG/serpweft) finds missed clicks in Search Console
- [Citesharp](https://github.com/PRATKIG/citesharp) scores a page for AI search readiness
- [Keyntry](https://github.com/PRATKIG/keyntry) groups keywords and finds content gaps

Found a bug or missing something? [Open an issue](https://github.com/PRATKIG/luminaudit/issues).

## Development

```bash
git clone https://github.com/PRATKIG/luminaudit && cd luminaudit
pip install -e .
python -m unittest discover -s tests
```

## License

MIT

## About the author

Hi, I'm Prateek. I founded [SettleBuddy](https://settlebuddy.io), one AI app for your whole move to a new country. It covers visas, housing, learning the language and settling in.

Made by **Prateek Singh** ([Instagram](https://www.instagram.com/yours_trulyprateek/)), founder of **SettleBuddy** ([settlebuddy.io](https://settlebuddy.io))
