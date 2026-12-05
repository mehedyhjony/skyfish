"""Tunnel helper: expose the local collector through an installed tunneler.

Only wraps binaries the operator already has. Nothing is bundled and nothing is
installed on the operator's behalf.
"""

from __future__ import annotations

import re
import shutil
import subprocess
from typing import Callable, Iterable

TOOLS: dict[str, list[str]] = {
    "cloudflared": ["cloudflared", "tunnel", "--url", "http://127.0.0.1:{port}"],
    "ngrok": ["ngrok", "http", "{port}"],
    "bore": ["bore", "local", "{port}", "--to", "bore.pub"],
}

HINTS = {
    "cloudflared": "https://developers.cloudflare.com/cloudflare-one/connections/connect-networks/downloads/",
    "ngrok": "https://ngrok.com/download",
    "bore": "cargo install bore-cli",
}

URL_PATTERNS = (
    re.compile(r"https://[a-z0-9][a-z0-9-]*\.trycloudflare\.com"),
    re.compile(r"https://[a-z0-9][a-z0-9-]*\.ngrok-free\.app"),
    re.compile(r"https://[a-z0-9][a-z0-9-]*\.ngrok\.io"),
    re.compile(r"https?://[a-z0-9][a-z0-9-]*\.loca\.lt"),
    re.compile(r"bore\.pub:\d{2,5}"),
)


def available() -> list[str]:
    return [name for name in TOOLS if shutil.which(name)]


def command(tool: str, port: int) -> list[str]:
    if tool not in TOOLS:
        raise SystemExit(f"unknown tunnel tool: {tool} (known: {', '.join(TOOLS)})")
    return [part.format(port=port) for part in TOOLS[tool]]


def find_url(lines: Iterable[str]) -> str | None:
    for line in lines:
        for pattern in URL_PATTERNS:
            match = pattern.search(line)
            if match:
                url = match.group(0)
                return url if url.startswith("http") else f"http://{url}"
    return None


def start(tool: str, port: int, out: Callable[[str], None] = print) -> int:
    argv = command(tool, port)
    if shutil.which(argv[0]) is None:
        out(f"  {argv[0]} not found — install it: {HINTS.get(tool, 'see the project page')}")
        return 2

    out(f"  running: {' '.join(argv)}")
    process = subprocess.Popen(
        argv,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        bufsize=1,
    )
    announced = False
    try:
        assert process.stdout is not None
        for line in process.stdout:
            text = line.rstrip()
            if text:
                out(f"  | {text}")
            if not announced:
                url = find_url([text])
                if url:
                    announced = True
                    out("")
                    out(f"  public base URL: {url}")
                    out(f"  use it:  --base-url {url}")
                    out("")
        return process.wait()
    except KeyboardInterrupt:
        process.terminate()
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
        return 0
