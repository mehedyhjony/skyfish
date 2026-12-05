"""Guided campaign setup — target, constants, template gaps, clone, touch.

Every step goes through the same dispatch as the CLI, and the template gaps are
read from the real dossier gate, so the wizard cannot produce a touch the gate
would refuse.
"""

from __future__ import annotations

from typing import Callable

from . import render

Ask = Callable[[str], str]
Dispatch = Callable[[list[str]], int]
Out = Callable[[str], None]

TARGET_FLAGS = (
    ("--preferred-name", "preferred name", "preferred_name"),
    ("--email", "email", "email"),
    ("--phone", "phone", "phone"),
    ("--title", "title", "title"),
    ("--team", "team", "team"),
    ("--manager", "manager", "manager"),
    ("--office", "office", "office"),
    ("--employee-id", "employee id", "employee_id"),
)

CONSTANTS = ("sender_name", "sender_org", "sender_title", "system_name", "deadline", "action_url")


def _ask(ask: Ask, label: str, default: str = "") -> str:
    suffix = f" [{default}]" if default else ""
    raw = ask(f"  {label}{suffix}> ").strip()
    return raw or default


def run(ask: Ask = input, dispatch: Dispatch | None = None, out: Out = print) -> int:
    if dispatch is None:
        from .cli import main as dispatch

    out("")
    out("  guided campaign setup — blank accepts the default")

    campaign = _ask(ask, "campaign", "acme")
    name = _ask(ask, "target name")
    if not name:
        out("  a target name is required")
        return 1

    values: dict[str, str] = {"name": name}
    argv = ["target", "add", "--campaign", campaign, "--name", name]
    for flag, label, field in TARGET_FLAGS:
        value = _ask(ask, label)
        if value:
            argv += [flag, value]
            values[field] = value
    code = dispatch(argv)
    if code:
        return code

    out("")
    out("  campaign constants — blank skips the key")
    for key in CONSTANTS:
        value = _ask(ask, key)
        if value:
            dispatch(
                ["constant", "set", "--campaign", campaign,
                 "--key", key, "--value", value]
            )
            values[key] = value

    out("")
    template = _ask(ask, "template", "email_invoice")
    lever = _ask(ask, "lever", "urgency")

    # Ask for whatever the gate still cannot fill, rather than letting the touch
    # fail after the operator has answered twenty questions.
    missing = render.gate(render.templates_root(), template, values)
    if missing:
        out("")
        out(f"  {template} still needs: {', '.join(missing)}")
        for key in missing:
            value = _ask(ask, key)
            if value:
                dispatch(
                    ["constant", "set", "--campaign", campaign,
                     "--key", key, "--value", value]
                )
                values[key] = value

    dispatch(["target", "check", "--campaign", campaign, "--name", name])

    out("")
    page_url = _ask(ask, "landing page to clone (blank to skip)")
    page_dir = ""
    if page_url:
        page_dir = _ask(ask, "clone directory", "site")
        code = dispatch(["clone", "--url", page_url, "--out", page_dir])
        if code:
            return code

    base = _ask(ask, "base url", "http://127.0.0.1:8080")
    code = dispatch(
        ["touch", "add", "--campaign", campaign, "--target", name,
         "--template", template, "--lever", lever, "--base-url", base]
    )
    if code:
        return code

    serve = "skyfish serve --port 8080 --redirect <real site>"
    if page_dir:
        serve += f" --page {page_dir}"
    out("")
    out("  next:")
    out(f"    {serve}")
    out(f"    skyfish report --campaign {campaign}")
    out("")
    return 0
