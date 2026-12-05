import sqlite3
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

from skyfish import db, server


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None  # surface the 3xx as an HTTPError instead of following


OPENER = urllib.request.build_opener(NoRedirect)


def fetch(url, method="GET", data=None):
    request = urllib.request.Request(url, method=method, data=data)
    try:
        with OPENER.open(request, timeout=5) as response:
            return response.status, response.headers, response.read()
    except urllib.error.HTTPError as exc:
        try:
            return exc.code, exc.headers, exc.read()
        finally:
            exc.close()


class CollectorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        root = Path(cls.tmp.name)
        cls.db_path = root / "campaign.db"

        conn = db.connect(cls.db_path)
        conn.execute(
            "INSERT INTO targets (campaign, name) VALUES ('c', 'Dana')"
        )
        conn.execute(
            "INSERT INTO touches (target_id, template, channel, lever, token, sent_at) "
            "VALUES (1, 'email_invoice', 'email', 'urgency', 'tok123', "
            "'2026-12-04T09:00:00+00:00')"
        )
        conn.commit()
        conn.close()

        page = root / "site"
        (page / "assets").mkdir(parents=True)
        (page / "index.html").write_text(
            '<form method="post" action="/s/{{token}}"></form>', encoding="utf-8"
        )
        (page / "assets" / "x.css").write_text("body{}", encoding="utf-8")

        handler = server.make_handler(
            cls.db_path, "https://real.test/", str(page), quiet=True
        )
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        cls.port = cls.httpd.server_address[1]
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        cls.tmp.cleanup()

    def url(self, path):
        return f"http://127.0.0.1:{self.port}{path}"

    def events(self, kind):
        conn = sqlite3.connect(str(self.db_path))
        try:
            return conn.execute(
                "SELECT COUNT(*) FROM events WHERE kind = ?", (kind,)
            ).fetchone()[0]
        finally:
            conn.close()

    def test_open_returns_a_pixel(self):
        status, headers, body = fetch(self.url("/t/tok123.gif"))
        self.assertEqual(status, 200)
        self.assertEqual(headers["Content-Type"], "image/gif")
        self.assertTrue(body.startswith(b"GIF89a"))
        self.assertEqual(self.events("open"), 1)

    def test_click_redirects_and_records(self):
        status, headers, _ = fetch(self.url("/c/tok123"))
        self.assertEqual(status, 302)
        self.assertEqual(headers["Location"], "https://real.test/")
        self.assertEqual(self.events("click"), 1)

    def test_unknown_token_is_rejected_without_an_event(self):
        before = self.events("click")
        status, _, _ = fetch(self.url("/c/deadbeef"))
        self.assertEqual(status, 404)
        self.assertEqual(self.events("click"), before)

    def test_page_redirects_to_the_trailing_slash_form(self):
        status, headers, _ = fetch(self.url("/p/tok123"))
        self.assertEqual(status, 301)
        self.assertEqual(headers["Location"], "/p/tok123/")

    def test_page_substitutes_the_token(self):
        status, headers, body = fetch(self.url("/p/tok123/"))
        self.assertEqual(status, 200)
        self.assertIn("text/html", headers["Content-Type"])
        self.assertIn(b'action="/s/tok123"', body)
        self.assertNotIn(b"{{token}}", body)

    def test_page_assets_are_served_from_the_bundle(self):
        status, headers, body = fetch(self.url("/p/tok123/assets/x.css"))
        self.assertEqual(status, 200)
        self.assertEqual(headers["Content-Type"], "text/css; charset=utf-8")
        self.assertEqual(body, b"body{}")

    def test_page_traversal_is_refused(self):
        status, _, _ = fetch(self.url("/p/tok123/../../campaign.db"))
        self.assertEqual(status, 404)

    def test_page_requires_a_known_token(self):
        status, _, _ = fetch(self.url("/p/deadbeef/"))
        self.assertEqual(status, 404)

    def test_submit_records_and_bounces_to_the_real_site(self):
        status, headers, _ = fetch(self.url("/s/tok123"), method="POST", data=b"user=a&pass=b")
        self.assertEqual(status, 303)
        self.assertEqual(headers["Location"], "https://real.test/")
        self.assertEqual(self.events("submit"), 1)

    def test_submit_stores_no_field_values(self):
        fetch(self.url("/s/tok123"), method="POST", data=b"username=secret&password=hunter2")
        conn = sqlite3.connect(str(self.db_path))
        try:
            rows = conn.execute("SELECT * FROM events WHERE kind = 'submit'").fetchall()
        finally:
            conn.close()
        self.assertTrue(rows)
        flat = " ".join(str(value) for row in rows for value in row)
        self.assertNotIn("secret", flat)
        self.assertNotIn("hunter2", flat)

    def test_report_route_accepts_a_post(self):
        status, _, _ = fetch(self.url("/r/tok123"), method="POST")
        self.assertEqual(status, 204)
        self.assertEqual(self.events("report"), 1)


if __name__ == "__main__":
    unittest.main()
