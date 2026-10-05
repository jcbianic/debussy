"""The console page's shell (proposal 2026-10-05-d11): index.html only links its
script, style and fonts, each of them a file bin/console serves from bridge/console/."""
import re
import unittest
from html.parser import HTMLParser

from tests.support import ROOT

CONSOLE = ROOT / "bridge/console"
GENERATED = {"/manifest.webmanifest"}   # answered by bin/console itself, no file behind it


class Shell(HTMLParser):
    def __init__(self):
        super().__init__()
        self.refs, self.scripts, self.inline, self.styles = [], [], [], 0
        self._in_script = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag == "script":
            self._in_script = True
            if a.get("src"):
                self.scripts.append(a["src"])
                self.refs.append(a["src"])
        elif tag == "link" and a.get("href"):
            self.refs.append(a["href"])
        elif tag == "style":
            self.styles += 1

    def handle_endtag(self, tag):
        if tag == "script":
            self._in_script = False

    def handle_data(self, data):
        if self._in_script and data.strip():
            self.inline.append(data.strip()[:80])


class Page(unittest.TestCase):
    def setUp(self):
        self.page = Shell()
        self.page.feed((CONSOLE / "index.html").read_text())

    def test_no_inline_script_or_style(self):
        # a rebased hunk that puts code back in index.html: it belongs in app.js or console.css
        self.assertEqual(self.page.inline, [])
        self.assertEqual(self.page.styles, 0)

    def test_every_local_reference_is_a_file(self):
        local = [r for r in self.page.refs if r.startswith("/") and r not in GENERATED]
        self.assertIn("/app.js", local)
        self.assertIn("/console.css", local)
        missing = [r for r in local if not (CONSOLE / r.lstrip("/")).is_file()]
        self.assertEqual(missing, [])

    def test_app_js_loads_last(self):
        # app.js reads the globals of the tab scripts and starts the page (connect()): after them
        self.assertEqual(self.page.scripts[-1], "/app.js")

    def test_css_fonts_are_woff2_files(self):
        urls = re.findall(r"url\(([^)]+)\)", (CONSOLE / "console.css").read_text())
        self.assertEqual(len(urls), 3)
        for u in urls:
            with self.subTest(url=u):
                self.assertRegex(u, r"^fonts/[a-z0-9-]+\.woff2$")
                self.assertEqual((CONSOLE / u).read_bytes()[:4], b"wOF2")


if __name__ == "__main__":
    unittest.main()
