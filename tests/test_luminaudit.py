import contextlib
import io
import sys
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path

from luminaudit import crawl, find_issues
from luminaudit.cli import main
from luminaudit.fetch import normalise

sys.path.insert(0, str(Path(__file__).parent.parent / "examples"))
from demo_site import Handler  # noqa: E402


class Normalising(unittest.TestCase):
    def test_same_page_same_url(self):
        self.assertEqual(normalise("HTTPS://A.io#top"), "https://a.io/")
        self.assertEqual(normalise("https://a.io/caf\u00e9 x?q=a b"), "https://a.io/caf%C3%A9%20x?q=a%20b")
        self.assertEqual(normalise("https://a.io/a%20b"), "https://a.io/a%20b")


class Audit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.base = f"http://127.0.0.1:{cls.server.server_port}"
        cls.crawl = crawl(cls.base)
        cls.issues = {i.id: i for i in find_issues(cls.crawl)}

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()

    def paths(self, issue):
        return [url.removeprefix(self.base) for url, _ in self.issues[issue].pages]

    def test_every_planted_problem_is_found(self):
        self.assertEqual({i: self.paths(i) for i in self.issues}, {
            "server-error": ["/report"],
            "broken-link": ["/gone"],
            "redirect-loop": ["/loop-a"],
            "redirect-chain": ["/old"],
            "sitemap-noindex": ["/draft"],
            "orphan": ["/draft", "/forgotten"],
            "duplicate-title": ["/shop/mugs", "/shop/tea"],
            "missing-h1": ["/shop/mugs"],
            "missing-alt": ["/shop/tea"],
        })

    def test_broken_link_names_its_source(self):
        self.assertIn(f"linked from {self.base}/ and 1 more", self.issues["broken-link"].pages[0][1])

    def test_empty_alt_is_fine(self):
        self.assertEqual(self.crawl.pages[self.base + "/shop/tea"].images_without_alt, 1)

    def test_depth_is_the_shortest_path(self):
        depths = {u.removeprefix(self.base): p.depth for u, p in self.crawl.pages.items()}
        self.assertEqual((depths["/"], depths["/shop"], depths["/shop/tea"], depths["/forgotten"]), (0, 1, 2, None))

    def test_robots_txt_is_obeyed(self):
        self.assertEqual(self.crawl.blocked, 1)
        self.assertNotIn(self.base + "/private/x", self.crawl.pages)

    def test_a_cut_short_crawl_does_not_guess_orphans(self):
        partial = crawl(self.base, limit=3)
        self.assertTrue(partial.truncated)
        self.assertEqual(len(partial.pages), 3)
        self.assertNotIn("orphan", {i.id for i in find_issues(partial)})

    def test_exit_codes(self):
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(main([self.base, "--json"]), 0)
            self.assertEqual(main([self.base, "--fail-on", "critical"]), 1)
            self.assertEqual(main(["http://127.0.0.1:9/"]), 1)


if __name__ == "__main__":
    unittest.main()
