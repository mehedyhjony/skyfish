import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

from skyfish import db, doclab


def start(handler):
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, httpd.server_address[1]


def get(url):
    try:
        with urllib.request.urlopen(url, timeout=5) as response:
            return response.status, response.headers, response.read()
    except urllib.error.HTTPError as exc:
        try:
            return exc.code, exc.headers, exc.read()
        finally:
            exc.close()


class SampleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.tmp.name)
        cls.written = doclab.write_samples(cls.root)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_every_sample_lands_on_disk(self):
        for name in doclab.SAMPLES:
            with self.subTest(sample=name):
                self.assertTrue((self.root / name).is_file())

    def test_readme_is_written(self):
        text = (self.root / "README.txt").read_text(encoding="utf-8")
        self.assertIn("benign training files", text)
        for name in doclab.SAMPLES:
            self.assertIn(name, text)

    def test_pdfs_have_a_header_and_a_trailer(self):
        for name in doclab.SAMPLES:
            if not name.endswith(".pdf"):
                continue
            with self.subTest(sample=name):
                data = (self.root / name).read_bytes()
                self.assertTrue(data.startswith(b"%PDF-1.7"))
                self.assertIn(b"xref", data)
                self.assertTrue(data.rstrip().endswith(b"%%EOF"))
                self.assertIn(b"/Type /Catalog", data)

    def test_polyglot_is_a_gif_and_a_zip(self):
        import zipfile

        data = (self.root / "polyglot.gif.zip").read_bytes()
        self.assertTrue(data.startswith(b"GIF89a"))
        self.assertIn(b"PK\x03\x04", data)
        with zipfile.ZipFile(self.root / "polyglot.gif.zip") as archive:
            self.assertEqual(archive.namelist(), ["readme.txt"])

    def test_svg_carries_a_script(self):
        data = (self.root / "script.svg").read_bytes()
        self.assertIn(b"<script>", data)
        self.assertIn(b"alert(", data)

    def test_jpeg_is_comment_segment_only(self):
        data = (self.root / "comment.jpg").read_bytes()
        self.assertTrue(data.startswith(b"\xff\xd8"))
        self.assertTrue(data.endswith(b"\xff\xd9"))
        self.assertIn(b"127.0.0.1", data)

    def test_no_sample_contains_a_real_exploit_primitive(self):
        """The set demonstrates structure; it must not carry shellcode."""
        for name in doclab.SAMPLES:
            data = (self.root / name).read_bytes()
            with self.subTest(sample=name):
                for bad in (b"\x90\x90\x90\x90", b"/bin/sh", b"cmd.exe /c",
                            b"powershell -e", b"calc.exe"):
                    self.assertNotIn(bad, data)


class ScanTests(unittest.TestCase):
    def test_js_action_is_detected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "js.pdf"
            path.write_bytes(doclab.sample_js_action())
            result = doclab.scan(path)
        tokens = [item["token"] for item in result["findings"]]
        self.assertEqual(result["type"], "pdf")
        self.assertIn("/JavaScript", tokens)
        self.assertIn("/OpenAction", tokens)

    def test_launch_action_is_detected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "launch.pdf"
            path.write_bytes(doclab.sample_launch_action())
            tokens = [i["token"] for i in doclab.scan(path)["findings"]]
        self.assertIn("/Launch", tokens)

    def test_appended_archive_is_detected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "poly.gif"
            path.write_bytes(doclab.sample_polyglot())
            findings = doclab.scan(path)["findings"]
        labels = [item["label"] for item in findings]
        self.assertTrue(any("appended zip archive" in label for label in labels))

    def test_inline_script_is_detected_in_svg(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "s.svg"
            path.write_bytes(doclab.sample_svg_script())
            findings = doclab.scan(path)["findings"]
        self.assertTrue(any(item["token"] == "<script" for item in findings))

    def test_clean_file_reports_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "plain.txt"
            path.write_text("nothing to see here\n", encoding="utf-8")
            result = doclab.scan(path)
        self.assertEqual(result["findings"], [])
        self.assertEqual(result["type"], "unknown")

    def test_offsets_are_sorted_and_real(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "js.pdf"
            path.write_bytes(doclab.sample_js_action())
            result = doclab.scan(path)
            data = path.read_bytes()
        offsets = [int(item["offset"]) for item in result["findings"]]
        self.assertEqual(offsets, sorted(offsets))
        for item in result["findings"]:
            start = int(item["offset"])
            self.assertTrue(
                data[start:start + len(str(item["token"]))].startswith(
                    str(item["token"]).encode()
                )
            )

    def test_format_scan_names_the_file_and_type(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "js.pdf"
            path.write_bytes(doclab.sample_js_action())
            text = doclab.format_scan(doclab.scan(path))
        self.assertIn("js.pdf", text)
        self.assertIn("pdf", text)
        self.assertIn("/OpenAction", text)


class ServeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        doclab.write_samples(self.root)
        self.seen = []
        self.httpd, self.port = start(
            doclab.make_handler(self.root, lambda name, ip: self.seen.append((name, ip)))
        )

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()
        self.tmp.cleanup()

    def url(self, path):
        return f"http://127.0.0.1:{self.port}{path}"

    def test_index_lists_the_samples(self):
        status, _, body = get(self.url("/"))
        self.assertEqual(status, 200)
        text = body.decode()
        for name in doclab.SAMPLES:
            self.assertIn(name, text)

    def test_pdf_is_served_with_the_right_type(self):
        status, headers, body = get(self.url("/openaction_js.pdf"))
        self.assertEqual(status, 200)
        self.assertEqual(headers["Content-Type"], "application/pdf")
        self.assertTrue(body.startswith(b"%PDF"))

    def test_svg_type_is_svg(self):
        _, headers, _ = get(self.url("/script.svg"))
        self.assertEqual(headers["Content-Type"], "image/svg+xml")

    def test_fetch_hook_fires_for_samples_only(self):
        get(self.url("/openaction_js.pdf"))
        get(self.url("/README.txt"))
        self.assertEqual(len(self.seen), 1)
        self.assertEqual(self.seen[0][0], "openaction_js.pdf")
        self.assertEqual(self.seen[0][1], "127.0.0.1")

    def test_traversal_is_refused(self):
        status, _, _ = get(self.url("/../secret.txt"))
        self.assertEqual(status, 404)

    def test_missing_file_is_404(self):
        status, _, _ = get(self.url("/nothere.pdf"))
        self.assertEqual(status, 404)


class RecordTests(unittest.TestCase):
    def test_a_fetch_becomes_an_open_event(self):
        with tempfile.TemporaryDirectory() as tmp:
            database = Path(tmp) / "doc.db"
            doclab.seed(database, "tok-doc")
            doclab.record_open(database, "tok-doc", "openaction_js.pdf", "127.0.0.1")
            conn = db.connect(database)
            try:
                rows = list(conn.execute("SELECT kind, ua FROM events"))
            finally:
                conn.close()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["kind"], "open")
        self.assertIn("openaction_js.pdf", rows[0]["ua"])

    def test_seed_replaces_the_previous_doclab_touch(self):
        with tempfile.TemporaryDirectory() as tmp:
            database = Path(tmp) / "doc.db"
            doclab.seed(database, "first")
            doclab.record_open(database, "first", "a.pdf", "127.0.0.1")
            doclab.seed(database, "second")
            conn = db.connect(database)
            try:
                tokens = [r["token"] for r in conn.execute("SELECT token FROM touches")]
                events = [r["token"] for r in conn.execute("SELECT token FROM events")]
            finally:
                conn.close()
        self.assertEqual(tokens, ["second"])
        self.assertEqual(events, [])


if __name__ == "__main__":
    unittest.main()
