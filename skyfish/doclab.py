"""Benign malicious-document samples and a static indicator scanner.

Nothing here exploits anything. The samples reproduce the *structure* of a
weaponised document — an auto-run action, a launch action, an embedded file, a
polyglot trailer — so learners can see what the delivery chain looks like and
practise detection. The only payload in the set is an alert dialog that most
viewers refuse to run anyway, which is itself the lesson.
"""

from __future__ import annotations

import io
import zipfile
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Callable, Iterable
from urllib.parse import unquote, urlparse

from . import db

# --------------------------------------------------------------- PDF builder


def _stream(data: bytes, extra: bytes = b"") -> bytes:
    return (
        b"<< /Length " + str(len(data)).encode() + b" " + extra + b">>\n"
        b"stream\n" + data + b"\nendstream"
    )


def _build_pdf(objects: list[bytes]) -> bytes:
    """Assemble objects with a correct xref table, so real parsers open it."""
    buffer = bytearray(b"%PDF-1.7\n%\xe2\xe3\xcf\xd3\n")
    offsets: list[int] = []
    for index, body in enumerate(objects, start=1):
        offsets.append(len(buffer))
        buffer += f"{index} 0 obj\n".encode() + body + b"\nendobj\n"
    xref_at = len(buffer)
    buffer += f"xref\n0 {len(objects) + 1}\n".encode()
    buffer += b"0000000000 65535 f \n"
    for offset in offsets:
        buffer += f"{offset:010d} 00000 n \n".encode()
    buffer += (
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\n"
        f"startxref\n{xref_at}\n%%EOF\n"
    ).encode()
    return bytes(buffer)


PAGE_CONTENT = (
    b"0.10 0.30 0.70 rg 20 20 260 160 re f\n"
    b"BT /F1 13 Tf 34 96 Td (doclab training sample) Tj ET\n"
)


def _page_objects(extra_catalog: bytes = b"", extra_objects: Iterable[bytes] = ()) -> list[bytes]:
    base = [
        b"<< /Type /Catalog /Pages 2 0 R " + extra_catalog + b">>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 200] "
        b"/Resources << /Font << /F1 5 0 R >> >> /Contents 6 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        _stream(PAGE_CONTENT),
    ]
    return base + list(extra_objects)


def sample_js_action() -> bytes:
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R /OpenAction 4 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 200] "
        b"/Resources << /Font << /F1 5 0 R >> >> /Contents 6 0 R >>",
        b"<< /Type /Action /S /JavaScript "
        b"/JS (app.alert\\('doclab: JavaScript action fired'\\)) >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        _stream(PAGE_CONTENT),
    ]
    return _build_pdf(objects)


def sample_launch_action() -> bytes:
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R /OpenAction 4 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 200] "
        b"/Resources << /Font << /F1 5 0 R >> >> /Contents 6 0 R >>",
        b"<< /Type /Action /S /Launch /F (cmd.exe) /Win32 (true) >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        _stream(PAGE_CONTENT),
    ]
    return _build_pdf(objects)


def sample_embedded_file() -> bytes:
    attachment = b"doclab attachment: this is a text file carried inside the PDF.\n"
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R /Names << /EmbeddedFiles 4 0 R >> >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 200] "
        b"/Resources << /Font << /F1 5 0 R >> >> /Contents 6 0 R >>",
        b"<< /Names [(readme.txt) 7 0 R] >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        _stream(PAGE_CONTENT),
        b"<< /Type /Filespec /F (readme.txt) /EF << /F 8 0 R >> >>",
        _stream(attachment, b"/Type /EmbeddedFile /Subtype /text#2Fplain "),
    ]
    return _build_pdf(objects)


def sample_uri_action() -> bytes:
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R /OpenAction 4 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 300 200] "
        b"/Resources << /Font << /F1 5 0 R >> >> /Contents 6 0 R >>",
        b"<< /Type /Action /S /URI /URI (http://127.0.0.1:8099/s/token) >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        _stream(PAGE_CONTENT),
    ]
    return _build_pdf(objects)


GIF_PIXEL = (
    b"GIF89a\x01\x00\x01\x00\x80\x00\x00\x00\x00\x00\xff\xff\xff"
    b"!\xf9\x04\x01\x00\x00\x00\x00,\x00\x00\x00\x00\x01\x00\x01\x00\x00"
    b"\x02\x02D\x01\x00;"
)


def sample_polyglot() -> bytes:
    """A valid GIF whose tail is a valid ZIP — binwalk sees two formats."""
    payload = io.BytesIO()
    with zipfile.ZipFile(payload, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("readme.txt", "doclab polyglot payload\n")
    return GIF_PIXEL + payload.getvalue()


def sample_svg_script() -> bytes:
    return (
        b"<svg xmlns=\"http://www.w3.org/2000/svg\" width=\"300\" height=\"200\" "
        b"viewBox=\"0 0 300 200\">\n"
        b"  <rect width=\"300\" height=\"200\" fill=\"#1f4e8c\"/>\n"
        b"  <text x=\"24\" y=\"108\" fill=\"#fff\" font-family=\"sans-serif\" "
        b"font-size=\"14\">doclab training sample</text>\n"
        b"  <script>alert('doclab: SVG script executed for ' + document.domain)</script>\n"
        b"</svg>\n"
    )


def sample_exif_comment() -> bytes:
    """JPEG with a COM segment: metadata as a carrier, no pixels needed."""
    comment = b"comment: http://127.0.0.1:8099/s/token"
    segment = b"\xff\xfe" + (len(comment) + 2).to_bytes(2, "big") + comment
    return b"\xff\xd8" + segment + b"\xff\xd9"


SAMPLES: dict[str, tuple[bytes, str]] = {
    "openaction_js.pdf": (
        sample_js_action(),
        "Auto-run JavaScript action on open (/OpenAction -> /JavaScript). "
        "Most viewers prompt or refuse; the sample shows the structure.",
    ),
    "launch_action.pdf": (
        sample_launch_action(),
        "Launch action on open (/Launch). Blocked by modern viewers; shows the "
        "class that historically executed a local binary.",
    ),
    "embedded_file.pdf": (
        sample_embedded_file(),
        "Embedded file attachment (/EmbeddedFile). The carrier for a second-stage "
        "document; no code runs by itself.",
    ),
    "uri_action.pdf": (
        sample_uri_action(),
        "URI action on open (/URI). Demonstrates an outbound callback from a "
        "document viewer, which is how delivery is confirmed.",
    ),
    "polyglot.gif.zip": (
        sample_polyglot(),
        "GIF that is also a ZIP. Demonstrates format confusion and why a file "
        "extension is not a type check.",
    ),
    "script.svg": (
        sample_svg_script(),
        "SVG with an inline script. Scripts run on direct navigation and are "
        "blocked when the SVG is loaded as an image — context matters.",
    ),
    "comment.jpg": (
        sample_exif_comment(),
        "JPEG with a COM segment carrying a URL. Metadata as a carrier; no image "
        "data at all.",
    ),
}

INDICATORS = (
    (b"/JavaScript", "JavaScript action"),
    (b"/JS", "JS action"),
    (b"/OpenAction", "action on open"),
    (b"/AA", "additional actions"),
    (b"/Launch", "launch external program"),
    (b"/EmbeddedFile", "embedded file"),
    (b"/RichMedia", "rich media"),
    (b"/XFA", "XFA form"),
    (b"/JBIG2Decode", "JBIG2 image decoder"),
    (b"/ObjStm", "object stream"),
    (b"/URI", "external URI action"),
    (b"/AcroForm", "interactive form"),
)

APPENDED = (
    (b"PK\x03\x04", "zip archive"),
    (b"%PDF", "pdf document"),
    (b"\x1f\x8b", "gzip stream"),
    (b"Rar!", "rar archive"),
)


def write_samples(directory: str | Path) -> list[Path]:
    root = Path(directory)
    root.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    notes: list[str] = [
        "doclab sample set — benign training files.",
        "",
        "Every file here demonstrates document structure, not exploitation.",
        "Open them on a throwaway device or emulator, not a work laptop.",
        "",
    ]
    for name, (payload, note) in SAMPLES.items():
        path = root / name
        path.write_bytes(payload)
        written.append(path)
        notes.append(f"{name}\n  {note}\n")
    (root / "README.txt").write_text("\n".join(notes), encoding="utf-8")
    written.append(root / "README.txt")
    return written


def sniff(data: bytes) -> str:
    if data.startswith(b"%PDF"):
        return "pdf"
    if data.startswith(b"GIF8"):
        return "gif"
    if data.startswith(b"\xff\xd8"):
        return "jpeg"
    if data.startswith(b"\x89PNG"):
        return "png"
    head = data[:512].lstrip().lower()
    if head.startswith(b"<svg") or b"<svg" in head:
        return "svg"
    return "unknown"


def scan(path: str | Path, limit: int = 32_000_000) -> dict[str, object]:
    target = Path(path)
    data = target.read_bytes()[:limit]
    kind = sniff(data)

    findings: list[dict[str, object]] = []
    for token, label in INDICATORS:
        start = 0
        while True:
            offset = data.find(token, start)
            if offset < 0:
                break
            findings.append({"token": token.decode(), "label": label, "offset": offset})
            start = offset + 1
            if len(findings) > 400:
                break

    for magic, label in APPENDED:
        offset = data.find(magic, 1)
        if offset > 0:
            findings.append(
                {"token": magic.decode("latin-1"), "label": f"appended {label}", "offset": offset}
            )

    lowered = data.lower()
    if b"<script" in lowered:
        offset = lowered.find(b"<script")
        findings.append({"token": "<script", "label": "inline script", "offset": offset})

    findings.sort(key=lambda item: int(item["offset"]))
    return {
        "path": str(target),
        "bytes": len(data),
        "type": kind,
        "findings": findings,
    }


# ------------------------------------------------------------------ serving


CONTENT_TYPES = {
    ".pdf": "application/pdf",
    ".svg": "image/svg+xml",
    ".gif": "image/gif",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".zip": "application/zip",
    ".txt": "text/plain; charset=utf-8",
}


def make_handler(
    directory: str | Path,
    on_fetch: Callable[[str, str], None] | None = None,
) -> type[BaseHTTPRequestHandler]:
    """Serve the sample set. `on_fetch(name, ip)` fires on every sample GET."""
    root = Path(directory).resolve()

    class Handler(BaseHTTPRequestHandler):
        server_version = "doclab/1.0"
        protocol_version = "HTTP/1.1"

        def _send(self, status: int, body: bytes, content_type: str) -> None:
            self.send_response(status)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:  # noqa: N802 — http.server contract
            path = urlparse(self.path).path
            if path in ("/", "/index.html"):
                links = "".join(
                    f'<li><a href="/{name}">{name}</a></li>'
                    for name in sorted(SAMPLES)
                )
                body = (
                    "<!DOCTYPE html><meta charset='utf-8'>"
                    "<title>doclab samples</title>"
                    "<h1>doclab sample set</h1>"
                    "<p>Benign training files. Open on a throwaway device.</p>"
                    f"<ul>{links}</ul>"
                ).encode("utf-8")
                return self._send(200, body, "text/html; charset=utf-8")

            name = unquote(path.lstrip("/"))
            target = (root / name).resolve()
            if target != root and root not in target.parents:
                return self._send(404, b"not found", "text/plain")
            if not target.is_file():
                return self._send(404, b"not found", "text/plain")
            if on_fetch is not None and target.name in SAMPLES:
                try:
                    on_fetch(target.name, self.client_address[0])
                except Exception as exc:  # a logging failure must not 500 the file
                    print(f"  fetch hook failed: {exc}", flush=True)
            payload = target.read_bytes()
            return self._send(
                200,
                payload,
                CONTENT_TYPES.get(target.suffix.lower(), "application/octet-stream"),
            )

        def log_message(self, fmt: str, *args) -> None:
            print(f"  {self.client_address[0]} {fmt % args}", flush=True)

    return Handler


def serve(
    directory: str | Path,
    port: int,
    host: str = "127.0.0.1",
    on_fetch: Callable[[str, str], None] | None = None,
) -> None:
    httpd = ThreadingHTTPServer((host, port), make_handler(directory, on_fetch))
    httpd.daemon_threads = True
    print(f"doclab samples on http://{host}:{port}/  dir={Path(directory).resolve()}", flush=True)
    print("  open on a throwaway device; ctrl-c to stop", flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()


# ------------------------------------------------------------------- lab run


def record_open(db_path: str | Path, token: str, name: str, ip: str) -> None:
    """A document fetch is an open. Same table, same event, same report."""
    conn = db.connect(db_path)
    try:
        conn.execute(
            "INSERT INTO events (token, kind, at, ip, ua) VALUES (?, 'open', ?, ?, ?)",
            (
                token,
                datetime.now(timezone.utc).isoformat(timespec="seconds"),
                ip,
                f"doclab:{name}",
            ),
        )
        conn.commit()
    finally:
        conn.close()


def seed(db_path: str | Path, token: str, campaign: str = "lab",
         name: str = "Learner One") -> None:
    """One target, one document-delivery touch. Previous doclab touches go."""
    conn = db.connect(db_path)
    try:
        conn.execute(
            "INSERT INTO targets (campaign, name, preferred_name, email, title, team) "
            "VALUES (?, ?, ?, ?, ?, ?) "
            "ON CONFLICT (campaign, name) DO UPDATE SET email = excluded.email",
            (campaign, name, "Learner", "learner@example.test",
             "Analyst", "Operations"),
        )
        row = conn.execute(
            "SELECT id FROM targets WHERE campaign = ? AND name = ?", (campaign, name)
        ).fetchone()
        target_id = row["id"]
        conn.execute(
            "DELETE FROM events WHERE token IN "
            "(SELECT token FROM touches WHERE target_id = ? AND template = 'doclab_delivery')",
            (target_id,),
        )
        conn.execute(
            "DELETE FROM touches WHERE target_id = ? AND template = 'doclab_delivery'",
            (target_id,),
        )
        conn.execute(
            "INSERT INTO touches (target_id, template, channel, lever, token, sent_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (
                target_id, "doclab_delivery", "document", "curiosity", token,
                datetime.now(timezone.utc).isoformat(timespec="seconds"),
            ),
        )
        conn.commit()
    finally:
        conn.close()


def format_scan(result: dict[str, object]) -> str:
    lines = [
        f"  {Path(str(result['path'])).name}  {result['type']}  {result['bytes']} bytes",
    ]
    findings = result["findings"]
    if not findings:
        lines.append("    no structural indicators")
        return "\n".join(lines)
    for item in findings:
        lines.append(
            f"    {int(item['offset']):>8}  {item['token']:<14} {item['label']}"
        )
    return "\n".join(lines)


def run_lab(
    directory: str | Path,
    port: int,
    db_path: str | Path,
    token: str,
    host: str = "127.0.0.1",
    out: Callable[[str], None] | None = None,
) -> None:
    if out is None:
        def out(message: str = "") -> None:
            print(message, flush=True)

    seed(db_path, token)
    written = write_samples(directory)
    out("")
    out(f"  doclab — {len(SAMPLES)} samples in {Path(directory).resolve()}")
    out("")
    for path in written:
        if path.suffix == ".txt":
            continue
        out(format_scan(scan(path)))
    out("")
    out(f"  serving   http://{host}:{port}/")
    out(f"  token     {token}   (each sample fetch records an open)")
    out(f"  database  {Path(db_path).resolve()}")
    out(f"  report    skyfish report --campaign lab")
    out("")
    out("  open the URL on a throwaway device or emulator; ctrl-c to stop")
    out("")

    def hook(name: str, ip: str) -> None:
        out(f"  open      {name} from {ip}")
        record_open(db_path, token, name, ip)

    serve(directory, port, host, hook)
