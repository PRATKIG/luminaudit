"""A small website with planted problems. Run it, then audit http://127.0.0.1:8124"""

from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

FILLER = "<p>" + "This sentence is here to give the page enough words. " * 12 + "</p>"


def page(title: str, body: str, head: str = "", h1: bool = True) -> str:
    heading = f"<h1>{title}</h1>" if h1 else ""
    described = f'<meta name="description" content="About {title}">'
    return f"<html><head><title>{title}</title>{described}{head}</head><body>{heading}{body}{FILLER}</body></html>"


PAGES = {
    "/": page("Home", '<a href="/shop">Shop</a> <a href="/old">Old</a> <a href="/gone">Gone</a>'
                      '<a href="/report">Report</a> <a href="/private/x">Private</a>'),
    "/shop": page("Shop", '<a href="/shop/tea">Tea</a> <a href="/shop/mugs">Mugs</a> <a href="/loop-a">Loop</a>'),
    "/shop/tea": page("Tea and mugs", '<img src="/a.png"><img src="/b.png" alt="">'),
    "/shop/mugs": page("Tea and mugs", '<a href="/gone">Gone</a>', h1=False),
    "/new": page("New", '<a href="/">Home</a>'),
    "/forgotten": page("Forgotten", ""),
    "/draft": page("Draft", "", '<meta name="robots" content="noindex">'),
}
REDIRECTS = {"/old": "/older", "/older": "/new", "/loop-a": "/loop-b", "/loop-b": "/loop-a"}
SITEMAP = ["/", "/shop", "/forgotten", "/draft"]


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        path = self.path
        if path in REDIRECTS:
            self.send_response(301)
            self.send_header("Location", REDIRECTS[path])
            self.send_header("Content-Length", "0")
            self.end_headers()
        elif path == "/robots.txt":
            self.reply(200, "User-agent: *\nDisallow: /private/", "text/plain")
        elif path == "/sitemap.xml":
            base = f"http://{self.headers['Host']}"
            self.reply(200, "<urlset>" + "".join(f"<url><loc>{base}{p}</loc></url>" for p in SITEMAP) + "</urlset>",
                       "application/xml")
        elif path == "/report":
            self.reply(500, "error")
        elif path in PAGES:
            self.reply(200, PAGES[path])
        else:
            self.reply(404, "not found")

    def reply(self, status: int, body: str, kind: str = "text/html"):
        data = body.encode()
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    print("Demo site on http://127.0.0.1:8124 (Ctrl+C to stop)")
    ThreadingHTTPServer(("127.0.0.1", 8124), Handler).serve_forever()
