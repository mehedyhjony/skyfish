"""Static landing-page clone.

Fetches one page, rewrites its references to a local bundle, strips the parts of
a modern page that cannot survive the move (inline handlers, integrity hashes,
base tags), and points every form at the collector's submit route.

What it deliberately does not do: store submitted fields. The page posts to
`/s/<token>`, which records that a form was completed and discards the body.
"""

from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from typing import Callable
from urllib.parse import urljoin, urlparse
from urllib.request import Request, urlopen

VOID = {
    "area", "base", "br", "col", "embed", "hr", "img", "input",
    "link", "meta", "param", "source", "track", "wbr",
}

# tag -> attributes that name a sub-resource worth copying locally
DOWNLOAD_ATTRS = {
    "img": {"src"},
    "script": {"src"},
    "link": {"href"},
    "source": {"src"},
    "video": {"src", "poster"},
    "audio": {"src"},
    "input": {"src"},
}

SKIP_PREFIXES = ("data:", "mailto:", "tel:", "javascript:", "about:", "#")

CTYPE_SUFFIX = {
    "text/css": ".css",
    "image/png": ".png",
    "image/jpeg": ".jpg",
    "image/gif": ".gif",
    "image/svg+xml": ".svg",
    "image/webp": ".webp",
    "image/x-icon": ".ico",
    "font/woff2": ".woff2",
    "font/woff": ".woff",
    "text/javascript": ".js",
    "application/javascript": ".js",
}

CSS_URL = re.compile(r"url\(\s*(['\"]?)([^'\")]+)\1\s*\)")
DEFAULT_FORM_ACTION = "/s/{{token}}"
DEFAULT_MAX_BYTES = 8_000_000


def _escape(value: str) -> str:
    return (
        value.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def _charset(content_type: str) -> str:
    match = re.search(r"charset=([\w.-]+)", content_type or "", re.I)
    return match.group(1) if match else "utf-8"


def _suffix(path: str, content_type: str) -> str:
    ext = Path(urlparse(path).path).suffix.lower()
    if re.fullmatch(r"\.[a-z0-9]{1,5}", ext):
        return ext
    for key, value in CTYPE_SUFFIX.items():
        if (content_type or "").startswith(key):
            return value
    return ".bin"


def _is_css(path: str, content_type: str) -> bool:
    return (content_type or "").startswith("text/css") or path.lower().endswith(".css")


class Rewriter(HTMLParser):
    """Re-emits the document with references rewritten.

    A full parse and re-serialise rather than a regex pass: the output is
    normalised, which is acceptable for a simulation page and avoids the
    half-rewritten markup that string substitution produces.
    """

    def __init__(
        self,
        base: str,
        resolve: Callable[[str], str],
        keep_scripts: bool,
        form_action: str,
    ) -> None:
        super().__init__(convert_charrefs=False)
        self.base = base
        self.resolve = resolve
        self.keep_scripts = keep_scripts
        self.form_action = form_action
        self.out: list[str] = []
        self.forms = 0
        self.stripped_scripts = 0
        self._in_script = False

    # -- serialisation ---------------------------------------------------
    def _emit(self, tag: str, attrs: list[tuple[str, str | None]], void: bool) -> None:
        kept: list[tuple[str, str | None]] = []
        for name, value in attrs:
            if name is None:
                continue
            lname = name.lower()
            if lname.startswith("on"):
                continue  # inline handlers rarely survive a clone and often fire
            if lname in ("integrity", "nonce"):
                continue
            if value is not None and lname in DOWNLOAD_ATTRS.get(tag, set()):
                value = self.resolve(urljoin(self.base, value))
            if tag == "form" and lname == "action":
                value = self.form_action
            kept.append((name, value))

        if tag == "form":
            self.forms += 1
            names = {n.lower() for n, _ in kept}
            if "action" not in names:
                kept.append(("action", self.form_action))
            if "method" not in names:
                kept.append(("method", "post"))

        parts = [f"<{tag}"]
        for name, value in kept:
            parts.append(f" {name}" if value is None else f' {name}="{_escape(value)}"')
        self.out.append("".join(parts) + (" />" if void else ">"))

    # -- parser hooks ----------------------------------------------------
    def handle_decl(self, decl: str) -> None:
        self.out.append(f"<!{decl}>")

    def handle_comment(self, data: str) -> None:
        self.out.append(f"<!--{data}-->")

    def handle_pi(self, data: str) -> None:
        self.out.append(f"<?{data}>")

    def handle_data(self, data: str) -> None:
        if not self._in_script:
            self.out.append(data)

    def handle_entityref(self, name: str) -> None:
        self.out.append(f"&{name};")

    def handle_charref(self, name: str) -> None:
        self.out.append(f"&#{name};")

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        if tag == "script" and not self.keep_scripts:
            self._in_script = True
            self.stripped_scripts += 1
            return
        if tag == "base":
            return  # a cloned <base> rewrites every relative path in the page
        self._emit(tag, attrs, void=False)

    def handle_startendtag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        tag = tag.lower()
        if tag == "script" and not self.keep_scripts:
            self.stripped_scripts += 1
            return
        if tag == "base":
            return
        self._emit(tag, attrs, void=True)

    def handle_endtag(self, tag: str) -> None:
        tag = tag.lower()
        if tag == "script" and not self.keep_scripts:
            self._in_script = False
            return
        if tag == "base" or tag in VOID:
            return
        self.out.append(f"</{tag}>")


def _default_fetch(url: str, max_bytes: int, timeout: float) -> tuple[bytes, str]:
    request = Request(url, headers={"User-Agent": "skyfish-clone/1.2"})
    with urlopen(request, timeout=timeout) as response:
        content_type = response.headers.get("Content-Type", "")
        data = response.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise ValueError(f"exceeds {max_bytes} bytes")
    return data, content_type


def _asset_store(
    out_dir: Path,
    fetch: Callable[[str, int, float], tuple[bytes, str]],
    max_bytes: int,
    timeout: float,
):
    assets_dir = out_dir / "assets"
    assets_dir.mkdir(parents=True, exist_ok=True)
    cache: dict[str, str] = {}
    inflight: set[str] = set()
    saved: list[dict[str, object]] = []
    failed: list[dict[str, str]] = []

    def resolve(url: str) -> str:
        if not url or url.startswith(SKIP_PREFIXES):
            return url
        if url in cache:
            return cache[url]
        if url in inflight:
            return url
        parsed = urlparse(url)
        if parsed.scheme not in ("http", "https"):
            return url
        inflight.add(url)
        try:
            data, content_type = fetch(url, max_bytes, timeout)
        except Exception as exc:  # keep the absolute URL so the page still renders
            failed.append({"url": url, "error": str(exc)})
            cache[url] = url
            return url
        finally:
            inflight.discard(url)

        name = hashlib.sha256(url.encode("utf-8")).hexdigest()[:16]
        relative = f"assets/{name}{_suffix(url, content_type)}"
        payload = data
        if _is_css(url, content_type):
            payload = _rewrite_css(data, url, resolve)
        (out_dir / relative).write_bytes(payload)
        cache[url] = relative
        saved.append(
            {"url": url, "path": relative, "bytes": len(payload), "type": content_type}
        )
        return relative

    return resolve, saved, failed


def _rewrite_css(
    data: bytes, css_url: str, resolve: Callable[[str], str]
) -> bytes:
    text = data.decode("utf-8", "replace")

    def repl(match: re.Match[str]) -> str:
        quote, target = match.group(1), match.group(2)
        if target.startswith(SKIP_PREFIXES):
            return match.group(0)
        # stylesheets land beside their assets, so a bare filename is correct
        sibling = Path(resolve(urljoin(css_url, target))).name
        return f"url({quote}{sibling}{quote})"

    return CSS_URL.sub(repl, text).encode("utf-8")


def clone(
    url: str,
    out_dir: str | Path,
    keep_scripts: bool = False,
    form_action: str = DEFAULT_FORM_ACTION,
    max_bytes: int = DEFAULT_MAX_BYTES,
    timeout: float = 15.0,
    fetch: Callable[[str, int, float], tuple[bytes, str]] | None = None,
) -> dict[str, object]:
    fetch = fetch or _default_fetch
    target = Path(out_dir)
    target.mkdir(parents=True, exist_ok=True)

    page, content_type = fetch(url, max_bytes, timeout)
    source = page.decode(_charset(content_type), "replace")

    resolve, assets, failed = _asset_store(target, fetch, max_bytes, timeout)
    rewriter = Rewriter(url, resolve, keep_scripts, form_action)
    rewriter.feed(source)
    rewriter.close()

    document = "".join(rewriter.out)
    (target / "index.html").write_text(document, encoding="utf-8")

    meta: dict[str, object] = {
        "source": url,
        "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "bytes_in": len(page),
        "bytes_out": len(document.encode("utf-8")),
        "assets": assets,
        "failed": failed,
        "stripped_scripts": rewriter.stripped_scripts,
        "forms": rewriter.forms,
        "keep_scripts": keep_scripts,
        "form_action": form_action,
    }
    (target / "clone.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    return meta
