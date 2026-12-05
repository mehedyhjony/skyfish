"""Local teaching lab: target site, clone, token, collector — one command.

Everything binds 127.0.0.1. The target app accepts a form post and discards the
body, exactly like the collector, so nothing in the lab stores a secret.
"""

from __future__ import annotations

import secrets
import threading
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Callable
from urllib.parse import urlparse

from . import clone as clone_mod
from . import db, render, server

PAGES = ("northwind_sso", "acme_pay", "contoso_vpn")
CAMPAIGN = "lab"
TARGET_NAME = "Learner One"


def page_path(name: str) -> Path:
    path = render.templates_root() / "pages" / f"{name}.html"
    if not path.is_file():
        raise SystemExit(f"unknown lab page: {name} (have: {', '.join(PAGES)})")
    return path


def make_target_handler(html: str) -> type[BaseHTTPRequestHandler]:
    class Handler(BaseHTTPRequestHandler):
        server_version = "lab-target/1.0"
        protocol_version = "HTTP/1.1"

        def _send(self, status: int, body: str) -> None:
            payload = body.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def do_GET(self) -> None:  # noqa: N802 — http.server contract
            path = urlparse(self.path).path
            if path in ("/", "/login"):
                return self._send(200, html)
            if path == "/welcome":
                return self._send(
                    200,
                    "<h1>Signed in</h1><p>You reached the target application.</p>",
                )
            return self._send(404, "<h1>404</h1><p>Not found.</p>")

        def do_POST(self) -> None:  # noqa: N802 — http.server contract
            # A real app would authenticate here. The lab discards the body.
            self.close_connection = True
            self.send_response(303)
            self.send_header("Location", "/welcome")
            self.send_header("Content-Length", "0")
            self.end_headers()

        def log_message(self, fmt: str, *args) -> None:
            print(f"  target   | {self.client_address[0]} {fmt % args}", flush=True)

    return Handler


def seed(
    db_path: str | Path,
    token: str,
    campaign: str = CAMPAIGN,
    name: str = TARGET_NAME,
) -> None:
    """One target, one fresh touch. Previous lab touches are cleared."""
    conn = db.connect(db_path)
    try:
        conn.execute(
            "INSERT INTO targets (campaign, name, preferred_name, email, title, team, "
            "manager, office, employee_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?) "
            "ON CONFLICT (campaign, name) DO UPDATE SET email = excluded.email",
            (
                campaign, name, "Learner", "learner@example.test",
                "Analyst", "Operations", "R. Okonjo", "Lab", "L0001",
            ),
        )
        row = conn.execute(
            "SELECT id FROM targets WHERE campaign = ? AND name = ?", (campaign, name)
        ).fetchone()
        target_id = row["id"]
        conn.execute(
            "DELETE FROM events WHERE token IN "
            "(SELECT token FROM touches WHERE target_id = ?)",
            (target_id,),
        )
        conn.execute("DELETE FROM touches WHERE target_id = ?", (target_id,))
        conn.execute(
            "INSERT INTO touches (target_id, template, channel, lever, token, sent_at) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (
                target_id,
                "email_invoice",
                "email",
                "urgency",
                token,
                datetime.now(timezone.utc).isoformat(timespec="seconds"),
            ),
        )
        conn.commit()
    finally:
        conn.close()


def run(
    page: str = "northwind_sso",
    target_port: int = 8090,
    collector_port: int = 8080,
    lab_dir: str | Path = "lab",
    db_path: str | Path | None = None,
    out: Callable[[str], None] | None = None,
) -> int:
    if out is None:
        def out(message: str = "") -> None:
            print(message, flush=True)

    html = page_path(page).read_text(encoding="utf-8")
    database = Path(db_path) if db_path else db.default_path()
    site = Path(lab_dir).resolve() / "clone"

    try:
        target = ThreadingHTTPServer(("127.0.0.1", target_port), make_target_handler(html))
    except OSError as exc:
        out(f"  target port {target_port} unavailable: {exc}")
        return 1
    target.daemon_threads = True
    threading.Thread(target=target.serve_forever, daemon=True).start()

    meta = clone_mod.clone(f"http://127.0.0.1:{target_port}/login", site)

    token = secrets.token_hex(16)
    seed(database, token)

    try:
        collector = ThreadingHTTPServer(
            ("127.0.0.1", collector_port),
            server.make_handler(
                database,
                f"http://127.0.0.1:{target_port}/welcome",
                str(site),
            ),
        )
    except OSError as exc:
        target.shutdown()
        out(f"  collector port {collector_port} unavailable: {exc}")
        return 1
    collector.daemon_threads = True

    out("")
    out("  lab up — everything bound to 127.0.0.1")
    out(f"  target    http://127.0.0.1:{target_port}/login   the real site")
    out(f"  clone     {site}   {len(meta['assets'])} assets, "
        f"{meta['stripped_scripts']} scripts stripped")
    out(f"  phishing  http://127.0.0.1:{collector_port}/p/{token}/   what the learner gets")
    out(f"  submit    POST /s/{token} -> target /welcome")
    out(f"  database  {database}")
    out(f"  report    skyfish report --campaign {CAMPAIGN}")
    out("")
    out("  ctrl-c to stop")
    out("")

    try:
        collector.serve_forever()
    except KeyboardInterrupt:
        out("")
    finally:
        collector.server_close()
        target.shutdown()
        target.server_close()
    return 0
