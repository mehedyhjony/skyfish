"""Template loading, placeholder resolution, and the dossier gate.

The gate is the point of the module: a template that names a field the dossier
cannot answer is refused before it ever reaches a target.
"""

from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any, Iterable, Mapping

PLACEHOLDER = re.compile(r"\{\{\s*([a-z0-9_]+)\s*\}\}")
_PACKAGE_ROOT = Path(__file__).resolve().parent.parent


class GateError(Exception):
    """A template cannot be filled from the available dossier."""

    def __init__(self, template: str, missing: Iterable[str]) -> None:
        self.template = template
        self.missing = sorted(set(missing))
        super().__init__(
            f"{template}: dossier incomplete — missing {', '.join(self.missing)}"
        )


def templates_root(explicit: str | None = None) -> Path:
    if explicit:
        return Path(explicit).expanduser().resolve()
    env = os.environ.get("SKYFISH_TEMPLATES")
    if env:
        return Path(env).expanduser().resolve()
    return _PACKAGE_ROOT / "templates"


def load_manifest(root: Path) -> dict[str, Any]:
    return json.loads((root / "manifest.json").read_text(encoding="utf-8"))


def template_entry(root: Path, name: str) -> dict[str, Any]:
    manifest = load_manifest(root)
    try:
        return manifest["templates"][name]
    except KeyError:
        known = ", ".join(sorted(manifest["templates"]))
        raise SystemExit(f"unknown template: {name} (known: {known})") from None


def read_template(root: Path, name: str) -> str:
    entry = template_entry(root, name)
    return (root / entry["path"]).read_text(encoding="utf-8")


def placeholders(text: str) -> set[str]:
    return set(PLACEHOLDER.findall(text))


def values_from(record: Mapping[str, Any]) -> dict[str, str]:
    """Flatten a DB row into non-empty string values."""
    out: dict[str, str] = {}
    for key, val in record.items():
        if val is None:
            continue
        text = str(val).strip()
        if text:
            out[key] = text
    return out


def gate(root: Path, name: str, values: Mapping[str, str]) -> list[str]:
    """Return every field the template needs and the dossier does not supply."""
    entry = template_entry(root, name)
    needed = set(entry.get("fields", [])) | placeholders(read_template(root, name))
    return sorted(field for field in needed if not values.get(field))


def render_text(root: Path, name: str, values: Mapping[str, str], strict: bool = True) -> str:
    text = read_template(root, name)
    if strict:
        missing = gate(root, name, values)
        if missing:
            raise GateError(name, missing)
    return PLACEHOLDER.sub(lambda m: values.get(m.group(1), ""), text)


def render_tree(node: Any, values: Mapping[str, str]) -> Any:
    """Render placeholders through nested JSON (pretext sheets)."""
    if isinstance(node, str):
        return PLACEHOLDER.sub(lambda m: values.get(m.group(1), ""), node)
    if isinstance(node, list):
        return [render_tree(item, values) for item in node]
    if isinstance(node, dict):
        return {key: render_tree(val, values) for key, val in node.items()}
    return node


def render_pretext(root: Path, name: str, values: Mapping[str, str]) -> dict[str, Any]:
    text = read_template(root, name)
    missing = gate(root, name, values)
    if missing:
        raise GateError(name, missing)
    return render_tree(json.loads(text), values)
