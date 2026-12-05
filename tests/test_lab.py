import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

from skyfish import clone, db, lab, render, server


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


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


def start(handler):
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, httpd.server_address[1]


class LabPageTests(unittest.TestCase):
    def test_shipped_pages_have_a_login_form(self):
        root = render.templates_root()
        for name in lab.PAGES:
            with self.subTest(page=name):
                html = (root / "pages" / f"{name}.html").read_text(encoding="utf-8")
                self.assertIn("<form", html)
                self.assertIn('method="post"', html)
                self.assertIn('action="', html)
                self.assertGreaterEqual(html.count("<input"), 2)

    def test_credential_pages_ask_for_a_password(self):
        root = render.templates_root()
        for name in ("northwind_sso", "contoso_vpn"):
            html = (root / "pages" / f"{name}.html").read_text(encoding="utf-8")
            self.assertIn('type="password"', html)

    def test_pages_declare_themselves_fictional(self):
        root = render.templates_root()
        for name in lab.PAGES:
            html = (root / "pages" / f"{name}.html").read_text(encoding="utf-8")
            self.assertIn("Fictional brand", html)

    def test_unknown_page_is_refused(self):
        with self.assertRaises(SystemExit):
            lab.page_path("no_such_page")


class TargetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        html = lab.page_path("northwind_sso").read_text(encoding="utf-8")
        cls.httpd, cls.port = start(lab.make_target_handler(html))

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def url(self, path):
        return f"http://127.0.0.1:{self.port}{path}"

    def test_login_page_is_served(self):
        status, headers, body = fetch(self.url("/login"))
        self.assertEqual(status, 200)
        self.assertIn("Northwind", body.decode())
        self.assertIn("text/html", headers["Content-Type"])

    def test_post_redirects_without_reading_the_body(self):
        status, headers, _ = fetch(self.url("/session"), method="POST", data=b"username=a&password=b")
        self.assertEqual(status, 303)
        self.assertEqual(headers["Location"], "/welcome")

    def test_welcome_page_is_reachable(self):
        status, _, body = fetch(self.url("/welcome"))
        self.assertEqual(status, 200)
        self.assertIn(b"Signed in", body)

    def test_unknown_path_is_404(self):
        status, _, _ = fetch(self.url("/nothing"))
        self.assertEqual(status, 404)


class LabFlowTests(unittest.TestCase):
    def test_clone_then_serve_then_submit(self):
        html = lab.page_path("acme_pay").read_text(encoding="utf-8")
        target, tport = start(lab.make_target_handler(html))

        with tempfile.TemporaryDirectory() as tmp:
            site = Path(tmp) / "clone"
            meta = clone.clone(f"http://127.0.0.1:{tport}/login", site)
            self.assertEqual(meta["forms"], 1)
            index = (site / "index.html").read_text(encoding="utf-8")
            self.assertIn('action="/s/{{token}}"', index)

            database = Path(tmp) / "lab.db"
            lab.seed(database, "tok-lab")

            collector, cport = start(
                server.make_handler(
                    database, f"http://127.0.0.1:{tport}/welcome", str(site), quiet=True
                )
            )
            try:
                status, _, body = fetch(f"http://127.0.0.1:{cport}/p/tok-lab/")
                self.assertEqual(status, 200)
                self.assertIn(b'action="/s/tok-lab"', body)

                status, headers, _ = fetch(
                    f"http://127.0.0.1:{cport}/s/tok-lab", method="POST", data=b"card=4242"
                )
                self.assertEqual(status, 303)
                self.assertEqual(headers["Location"], f"http://127.0.0.1:{tport}/welcome")

                conn = db.connect(database)
                try:
                    kinds = [r["kind"] for r in conn.execute("SELECT kind FROM events")]
                finally:
                    conn.close()
                self.assertEqual(kinds, ["submit"])
            finally:
                collector.shutdown()
                collector.server_close()

        target.shutdown()
        target.server_close()

    def test_seed_replaces_the_previous_touch(self):
        with tempfile.TemporaryDirectory() as tmp:
            database = Path(tmp) / "lab.db"
            lab.seed(database, "first")
            lab.seed(database, "second")
            conn = db.connect(database)
            try:
                tokens = [r["token"] for r in conn.execute("SELECT token FROM touches")]
            finally:
                conn.close()
        self.assertEqual(tokens, ["second"])


if __name__ == "__main__":
    unittest.main()
