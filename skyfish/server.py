"""Token-scoped event collector and optional cloned-page host.

Routes:
    GET  /t/<token>.gif   open      -> 1x1 GIF
    GET  /c/<token>       click     -> 302 to --redirect
    GET  /p/<token>       page      -> cloned index.html with {{token}} filled
    POST /s/<token>       submit    -> 303 to --redirect, body discarded unread
    POST /r/<token>       report    -> 204
    GET  /healthz         liveness

The submit route records that a form was completed and nothing else: the body is
never read, no field is stored. The cloned page posts there and is bounced to
the real site, so a submission looks like a normal redirect from the target's
side.
"""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

PIXEL = (
    b"GIF89a\x01\x00\x01\x00\x80\x00\x00\x00\x00\x00\xff\xff\xff"
    b"!\xf9\x04\x01\x00\x00\x00\x00,\x00\x00\x00\x00\x01\x00\x01\x00\x00"
    b"\x02\x02D\x01\x00;"
)


def known(db_path: str | Path, token: str) -> bool:
    conn = sqlite3.connect(str(db_path), timeout=5.0)
    try:
        return (
            conn.execute("SELECT 1 FROM touches WHERE token = ?", (token,)).fetchone()
            is not None
        )
    finally:
        conn.close()


def record(db_path: str | Path, token: str, kind: str, ip: str, ua: str) -> bool:
    """Store one event. Unknown tokens are rejected so scanners cannot pollute."""
    conn = sqlite3.connect(str(db_path), timeout=5.0)
    try:
        if not known(db_path, token):
            return False
        conn.execute(
            "INSERT INTO events (token, kind, at, ip, ua) VALUES (?, ?, ?, ?, ?)",
            (
                token,
                kind,
                datetime.now(timezone.utc).isoformat(timespec="seconds"),
                ip,
                ua[:255],
            ),
        )
        conn.commit()
        return True
    finally:
        conn.close()


def _token_from(path: str, prefix: str) -> str:
    token = path[len(prefix):].strip("/")
    if token.endswith(".gif"):
        token = token[:-4]
    return token


CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".htm": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".gif": "image/gif",
    ".svg": "image/svg+xml",
    ".ico": "image/x-icon",
    ".woff": "font/woff",
    ".woff2": "font/woff2",
    ".json": "application/json",
}


def make_handler(
    db_path: str | Path,
    redirect: str | None,
    page_dir: str | None = None,
    quiet: bool = False,
):
    db_path = str(db_path)
    page_root = Path(page_dir).resolve() if page_dir else None

    class Handler(BaseHTTPRequestHandler):
        server_version = "skyfish/1.2"
        protocol_version = "HTTP/1.1"

        def _client_ip(self) -> str:
            return self.client_address[0] if self.client_address else ""

        def _user_agent(self) -> str:
            return self.headers.get("User-Agent", "")

        def _event(self, token: str, kind: str) -> bool:
            if not token or len(token) > 128:
                return False
            return record(db_path, token, kind, self._client_ip(), self._user_agent())

        def _pixel(self) -> None:
            self.send_response(200)
            self.send_header("Content-Type", "image/gif")
            self.send_header("Content-Length", str(len(PIXEL)))
            self.send_header("Cache-Control", "no-store, no-cache, must-revalidate")
            self.end_headers()
            self.wfile.write(PIXEL)

        def _empty(self, status: int) -> None:
            self.send_response(status)
            self.send_header("Content-Length", "0")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()

        def _redirect(self, status: int) -> None:
            self.send_response(status)
            self.send_header("Location", redirect or "/")
            self.send_header("Content-Length", "0")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()

        def _page(self, token: str, rest: str, trailing_slash: bool) -> None:
            """Serve the cloned bundle under /p/<token>/ so relative paths resolve."""
            if page_root is None or not token or not known(db_path, token):
                return self._empty(404)
            if not trailing_slash and not rest:
                self.send_response(301)
                self.send_header("Location", f"/p/{token}/")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return None
            target = (page_root / rest).resolve()
            if target != page_root and page_root not in target.parents:
                return self._empty(404)  # traversal out of the bundle
            if target.is_dir():
                target = target / "index.html"
            if not target.is_file():
                return self._empty(404)
            body = target.read_bytes()
            if target.name == "index.html":
                body = body.replace(b"{{token}}", token.encode())
            self.send_response(200)
            self.send_header(
                "Content-Type",
                CONTENT_TYPES.get(target.suffix.lower(), "application/octet-stream"),
            )
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:  # noqa: N802 — http.server contract
            path = urlparse(self.path).path
            if path == "/healthz":
                return self._empty(200)
            if path.startswith("/t/"):
                if self._event(_token_from(path, "/t/"), "open"):
                    return self._pixel()
                return self._empty(404)
            if path.startswith("/c/"):
                if not self._event(_token_from(path, "/c/"), "click"):
                    return self._empty(404)
                return self._redirect(302)
            if path.startswith("/p/"):
                token, _, rest = path[3:].partition("/")
                return self._page(token, rest, path.endswith("/"))
            return self._empty(404)

        def do_POST(self) -> None:  # noqa: N802 — http.server contract
            path = urlparse(self.path).path
            # The body is deliberately never read: submit is a boolean metric.
            self.close_connection = True
            if path.startswith("/s/"):
                self._event(_token_from(path, "/s/"), "submit")
                return self._redirect(303)
            if path.startswith("/r/"):
                self._event(_token_from(path, "/r/"), "report")
                return self._empty(204)
            return self._empty(404)

        def log_message(self, fmt: str, *args) -> None:
            if not quiet:
                print(f"{self._client_ip()} {fmt % args}", flush=True)

    return Handler


def serve(
    db_path: str | Path,
    host: str,
    port: int,
    redirect: str | None,
    page_dir: str | None = None,
    quiet: bool = False,
) -> None:
    handler = make_handler(db_path, redirect, page_dir, quiet)
    httpd = ThreadingHTTPServer((host, port), handler)
    httpd.daemon_threads = True
    print(f"collector on http://{host}:{port}  db={Path(db_path).resolve()}", flush=True)
    print("  open   GET  /t/<token>.gif", flush=True)
    print(f"  click  GET  /c/<token>  -> {redirect or '/'}", flush=True)
    if page_dir:
        print(f"  page   GET  /p/<token>  <- {Path(page_dir).resolve()}/index.html", flush=True)
    print(f"  submit POST /s/<token>  -> {redirect or '/'}", flush=True)
    print("  report POST /r/<token>", flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()
