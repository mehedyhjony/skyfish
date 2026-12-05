import json
import tempfile
import unittest
from pathlib import Path

from skyfish import clone

PAGE = """<!DOCTYPE html>
<html><head>
<base href="https://real.test/">
<link rel="stylesheet" href="/static/app.css" integrity="sha384-x" crossorigin>
<script src="/static/app.js"></script>
<script>track()</script>
</head>
<body onload="boot()">
<img src="/img/logo.png" onerror="steal()">
<form method="post" action="https://real.test/session">
  <input name="user"><input type="password" name="pass">
</form>
<form><input name="otp"></form>
<a href="/help">help</a>
<a href="mailto:help@real.test">mail</a>
</body></html>
"""

ASSETS = {
    "https://real.test/static/app.css": (b"body{background:url(/img/bg.png)}", "text/css"),
    "https://real.test/img/bg.png": (b"BG", "image/png"),
    "https://real.test/img/logo.png": (b"PNG", "image/png"),
    "https://real.test/static/app.js": (b"console.log(1)", "text/javascript"),
}


def stub_fetch(url, max_bytes, timeout):
    if url == "https://real.test/login":
        return PAGE.encode(), "text/html; charset=utf-8"
    if url in ASSETS:
        return ASSETS[url]
    raise OSError(f"404 {url}")


class CloneTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.out = Path(self.tmp.name) / "site"
        self.meta = clone.clone("https://real.test/login", self.out, fetch=stub_fetch)
        self.html = (self.out / "index.html").read_text(encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def test_scripts_are_stripped_by_default(self):
        self.assertNotIn("<script", self.html)
        self.assertNotIn("track()", self.html)
        self.assertEqual(self.meta["stripped_scripts"], 2)

    def test_inline_handlers_and_integrity_are_dropped(self):
        self.assertNotIn("onload", self.html)
        self.assertNotIn("onerror", self.html)
        self.assertNotIn("integrity", self.html)
        self.assertNotIn("<base", self.html)

    def test_resources_are_copied_and_rewritten(self):
        self.assertIn('src="assets/', self.html)
        self.assertIn('href="assets/', self.html)
        # logo, stylesheet, and the background the stylesheet pulls in.
        # app.js is absent because its <script> tag was stripped before fetch.
        self.assertEqual(len(self.meta["assets"]), 3)
        for asset in self.meta["assets"]:
            self.assertTrue((self.out / asset["path"]).is_file())

    def test_keep_scripts_downloads_and_keeps_them(self):
        with tempfile.TemporaryDirectory() as tmp:
            meta = clone.clone(
                "https://real.test/login", Path(tmp) / "site",
                keep_scripts=True, fetch=stub_fetch,
            )
            html = (Path(tmp) / "site" / "index.html").read_text(encoding="utf-8")
        self.assertIn("<script", html)
        self.assertEqual(meta["stripped_scripts"], 0)
        self.assertEqual(len(meta["assets"]), 4)
        self.assertIn("assets/", html)

    def test_stylesheet_urls_resolve_beside_the_stylesheet(self):
        css = next(a for a in self.meta["assets"] if a["path"].endswith(".css"))
        body = (self.out / css["path"]).read_text(encoding="utf-8")
        self.assertNotIn("/img/bg.png", body)
        target = body.split("url(")[1].split(")")[0].strip("'\"")
        self.assertTrue((self.out / "assets" / target).is_file())

    def test_forms_point_at_the_submit_route(self):
        self.assertEqual(self.html.count('action="/s/{{token}}"'), 2)
        self.assertEqual(self.meta["forms"], 2)
        # the second form had no method; GET would miss the collector
        self.assertIn('method="post"', self.html)

    def test_ordinary_links_are_left_alone(self):
        self.assertIn('href="/help"', self.html)
        self.assertIn('href="mailto:help@real.test"', self.html)
        urls = [a["url"] for a in self.meta["assets"]]
        self.assertNotIn("https://real.test/help", urls)

    def test_failed_asset_keeps_the_absolute_url(self):
        broken = PAGE.replace("/img/logo.png", "/img/missing.png")
        with tempfile.TemporaryDirectory() as tmp:
            meta = clone.clone(
                "https://real.test/login",
                Path(tmp) / "site",
                fetch=lambda url, mb, to: (
                    (broken.encode(), "text/html")
                    if url == "https://real.test/login"
                    else stub_fetch(url, mb, to)
                ),
            )
            html = (Path(tmp) / "site" / "index.html").read_text(encoding="utf-8")
        self.assertIn('src="https://real.test/img/missing.png"', html)
        self.assertEqual(len(meta["failed"]), 1)

    def test_clone_json_records_the_run(self):
        meta = json.loads((self.out / "clone.json").read_text(encoding="utf-8"))
        self.assertEqual(meta["source"], "https://real.test/login")
        self.assertEqual(meta["form_action"], "/s/{{token}}")
        self.assertFalse(meta["keep_scripts"])
        self.assertIn("fetched_at", meta)


if __name__ == "__main__":
    unittest.main()
