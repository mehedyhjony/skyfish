"""Interactive front door.

Numbered menu over the same command functions the CLI uses — no second
implementation of the workflow, and every action still lands in the database the
CLI would have written.
"""

from __future__ import annotations

from typing import Callable

Ask = Callable[[str], str]
Dispatch = Callable[[list[str]], int]
Out = Callable[[str], None]

MENU = (
    ("1", "campaign", "add or update a target"),
    ("2", "constants", "set campaign-wide values"),
    ("3", "check", "run the dossier gate"),
    ("4", "clone", "clone a landing page"),
    ("5", "touch", "log a touch and print links"),
    ("6", "serve", "run the collector"),
    ("7", "page", "run the collector with a cloned page"),
    ("8", "report", "write the campaign report"),
    ("9", "tunnel", "expose the collector through a tunnel"),
    ("10", "doclab", "document samples, scanner, delivery"),
    ("0", "quit", "exit"),
)

TARGET_FLAGS = (
    ("--email", "email"),
    ("--phone", "phone"),
    ("--title", "title"),
    ("--team", "team"),
    ("--manager", "manager"),
    ("--office", "office"),
    ("--employee-id", "employee id"),
)


def _ask(ask: Ask, label: str, default: str | None = None) -> str:
    suffix = f" [{default}]" if default else ""
    raw = ask(f"  {label}{suffix}> ").strip()
    return raw or (default or "")


def _print_menu(out: Out) -> None:
    out("")
    out("  commands")
    for key, name, text in MENU:
        out(f"    {key}  {name:10} {text}")
    out("")


def _h_campaign(ask: Ask, dispatch: Dispatch, out: Out) -> int:
    campaign = _ask(ask, "campaign", "acme")
    name = _ask(ask, "target name")
    if not name:
        out("  name is required")
        return 1
    argv = ["target", "add", "--campaign", campaign, "--name", name]
    for flag, label in TARGET_FLAGS:
        value = _ask(ask, label)
        if value:
            argv += [flag, value]
    return dispatch(argv)


def _h_constants(ask: Ask, dispatch: Dispatch, out: Out) -> int:
    campaign = _ask(ask, "campaign", "acme")
    while True:
        pair = _ask(ask, "key=value (blank to stop)")
        if not pair:
            return 0
        if "=" not in pair:
            out("  needs key=value")
            continue
        key, value = pair.split("=", 1)
        dispatch(
            ["constant", "set", "--campaign", campaign,
             "--key", key.strip(), "--value", value.strip()]
        )


def _h_check(ask: Ask, dispatch: Dispatch, out: Out) -> int:
    campaign = _ask(ask, "campaign", "acme")
    name = _ask(ask, "target name")
    if not name:
        return 1
    return dispatch(["target", "check", "--campaign", campaign, "--name", name])


def _h_clone(ask: Ask, dispatch: Dispatch, out: Out) -> int:
    url = _ask(ask, "page url")
    if not url:
        return 1
    target = _ask(ask, "output directory", "site")
    argv = ["clone", "--url", url, "--out", target]
    if _ask(ask, "keep scripts? (y/N)", "n").lower().startswith("y"):
        argv.append("--keep-scripts")
    return dispatch(argv)


def _h_touch(ask: Ask, dispatch: Dispatch, out: Out) -> int:
    campaign = _ask(ask, "campaign", "acme")
    name = _ask(ask, "target name")
    template = _ask(ask, "template", "email_invoice")
    lever = _ask(ask, "lever", "urgency")
    base = _ask(ask, "base url", "http://127.0.0.1:8080")
    if not name:
        return 1
    return dispatch(
        ["touch", "add", "--campaign", campaign, "--target", name,
         "--template", template, "--lever", lever, "--base-url", base]
    )


def _serve_argv(ask: Ask, page: bool) -> list[str]:
    port = _ask(ask, "port", "8080")
    argv = ["serve", "--port", port]
    redirect = _ask(ask, "redirect after submit")
    if redirect:
        argv += ["--redirect", redirect]
    if page:
        directory = _ask(ask, "page directory", "site")
        argv += ["--page", directory]
    return argv


def _h_serve(ask: Ask, dispatch: Dispatch, out: Out) -> int:
    return dispatch(_serve_argv(ask, page=False))


def _h_page(ask: Ask, dispatch: Dispatch, out: Out) -> int:
    return dispatch(_serve_argv(ask, page=True))


def _h_report(ask: Ask, dispatch: Dispatch, out: Out) -> int:
    campaign = _ask(ask, "campaign", "acme")
    destination = _ask(ask, "output file (blank for stdout)")
    argv = ["report", "--campaign", campaign]
    if destination:
        argv += ["--out", destination]
    return dispatch(argv)


def _h_tunnel(ask: Ask, dispatch: Dispatch, out: Out) -> int:
    port = _ask(ask, "port", "8080")
    tool = _ask(ask, "tool (cloudflared/ngrok/bore, blank to auto)")
    argv = ["tunnel", "--port", port]
    if tool:
        argv += ["--tool", tool]
    return dispatch(argv)


def _h_doclab(ask: Ask, dispatch: Dispatch, out: Out) -> int:
    port = _ask(ask, "port", "8099")
    directory = _ask(ask, "sample directory", "doclab")
    return dispatch(["doclab", "--port", port, "--dir", directory])


HANDLERS = {
    "1": _h_campaign,
    "2": _h_constants,
    "3": _h_check,
    "4": _h_clone,
    "5": _h_touch,
    "6": _h_serve,
    "7": _h_page,
    "8": _h_report,
    "9": _h_tunnel,
    "10": _h_doclab,
}


def run(ask: Ask = input, dispatch: Dispatch | None = None, out: Out = print) -> int:
    if dispatch is None:
        from .cli import main as dispatch

    while True:
        _print_menu(out)
        try:
            choice = ask("  choice> ").strip()
        except (EOFError, KeyboardInterrupt):
            out("")
            return 0
        if choice in ("0", "q", "quit", "exit"):
            return 0
        handler = HANDLERS.get(choice)
        if handler is None:
            out("  unknown choice")
            continue
        try:
            code = handler(ask, dispatch, out)
        except (EOFError, KeyboardInterrupt):
            out("")
            return 0
        if code:
            out(f"  (exit {code})")
