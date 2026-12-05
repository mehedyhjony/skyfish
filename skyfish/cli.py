"""Command line interface for skyfish."""

from __future__ import annotations

import argparse
import json
import os
import secrets
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

if __package__ in (None, ""):
    # Direct execution (`python3 cli.py`) — put the project root on the path so
    # the relative imports below resolve against the package instead of failing.
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    __package__ = "skyfish"

from . import db, metrics, render, report
from . import __version__
from .banner import render_banner

TARGET_ARGS = (
    ("--preferred-name", "preferred_name", str),
    ("--email", "email", str),
    ("--phone", "phone", str),
    ("--title", "title", str),
    ("--tenure-months", "tenure_months", int),
    ("--manager", "manager", str),
    ("--team", "team", str),
    ("--tools", "tools", str),
    ("--timezone", "timezone", str),
    ("--hours", "hours", str),
    ("--recent-activity", "recent_activity", str),
    ("--comm-style", "comm_style", str),
    ("--employee-id", "employee_id", str),
    ("--office", "office", str),
    ("--start-date", "start_date", str),
)


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def parse_set(pairs: list[str] | None) -> dict[str, str]:
    out: dict[str, str] = {}
    for item in pairs or []:
        if "=" not in item:
            raise SystemExit(f"--set expects key=value, got: {item!r}")
        key, val = item.split("=", 1)
        key = key.strip()
        if not key:
            raise SystemExit("--set key cannot be empty")
        out[key] = val.strip()
    return out


def connect(args: argparse.Namespace):
    return db.connect(db_path(args))


def db_path(args: argparse.Namespace) -> Path:
    return Path(args.db) if args.db else db.default_path()


def target_row(conn, campaign: str, name: str):
    row = conn.execute(
        "SELECT * FROM targets WHERE campaign = ? AND name = ?", (campaign, name)
    ).fetchone()
    if row is None:
        raise SystemExit(f"no such target in {campaign!r}: {name}")
    return row


def load_constants(conn, campaign: str) -> dict[str, str]:
    """Engagement-wide values (sender identity, org name) set once per campaign."""
    return {
        row["key"]: row["value"]
        for row in conn.execute(
            "SELECT key, value FROM constants WHERE campaign = ?", (campaign,)
        )
    }


def merged_values(conn, campaign: str, row: Any, extras: dict[str, str]) -> dict[str, str]:
    values = render.values_from(dict(row))
    values.update(load_constants(conn, campaign))
    values.update({k: v for k, v in extras.items() if v})
    return values


# ---------------------------------------------------------------- commands


def cmd_init(args: argparse.Namespace) -> int:
    conn = connect(args)
    conn.close()
    print(f"initialised {db_path(args).resolve()}")
    return 0


def cmd_target_add(args: argparse.Namespace) -> int:
    fields = {"name": args.name}
    for _, dest, _typ in TARGET_ARGS:
        value = getattr(args, dest)
        if value is not None:
            fields[dest] = value

    conn = connect(args)
    existing = conn.execute(
        "SELECT id FROM targets WHERE campaign = ? AND name = ?",
        (args.campaign, args.name),
    ).fetchone()
    if existing:
        updates = {k: v for k, v in fields.items() if k != "name"}
        if updates:
            clause = ", ".join(f"{key} = ?" for key in updates)
            conn.execute(
                f"UPDATE targets SET {clause} WHERE id = ?",
                (*updates.values(), existing["id"]),
            )
        action = "updated"
    else:
        columns = ["campaign", *fields.keys()]
        placeholders = ", ".join("?" for _ in columns)
        conn.execute(
            f"INSERT INTO targets ({', '.join(columns)}) VALUES ({placeholders})",
            (args.campaign, *fields.values()),
        )
        action = "added"
    conn.commit()
    conn.close()
    print(f"{action} {args.name} in {args.campaign}")
    return 0


def cmd_target_list(args: argparse.Namespace) -> int:
    conn = connect(args)
    rows = conn.execute(
        "SELECT name, preferred_name, title, team, email FROM targets "
        "WHERE campaign = ? ORDER BY name",
        (args.campaign,),
    ).fetchall()
    if not rows:
        print(f"no targets in {args.campaign}")
        return 0
    print(f"{'NAME':28} {'PREF':10} {'TITLE':24} {'TEAM':18} EMAIL")
    for row in rows:
        print(
            f"{row['name'][:28]:28} {(row['preferred_name'] or '')[:10]:10} "
            f"{(row['title'] or '')[:24]:24} {(row['team'] or '')[:18]:18} "
            f"{row['email'] or ''}"
        )
    return 0


def cmd_target_show(args: argparse.Namespace) -> int:
    conn = connect(args)
    row = target_row(conn, args.campaign, args.name)
    for key in db.DOSSIER_FIELDS:
        value = row[key]
        print(f"{key:16} {'' if value is None else value}")
    return 0


def cmd_target_check(args: argparse.Namespace) -> int:
    root = render.templates_root(args.templates)
    manifest = render.load_manifest(root)
    conn = connect(args)
    row = target_row(conn, args.campaign, args.name)
    values = merged_values(conn, args.campaign, row, {})

    print(f"dossier gate: {args.name} ({args.campaign})")
    ready = 0
    for name in sorted(manifest["templates"]):
        missing = render.gate(root, name, values)
        dossier = [f for f in missing if f in db.DOSSIER_FIELDS]
        extras = [f for f in missing if f not in db.DOSSIER_FIELDS]
        if dossier:
            print(f"  BLOCK  {name:24} dossier: {', '.join(dossier)}")
        elif extras:
            print(f"  ready  {name:24} constants: {', '.join(extras)}")
            ready += 1
        else:
            print(f"  ready  {name:24}")
            ready += 1
    total = len(manifest["templates"])
    print(f"\n{ready}/{total} templates ready (dossier complete)")
    print("constants are campaign-wide: skyfish constant set --campaign ... --key ... --value ...")
    return 0


def cmd_constant_set(args: argparse.Namespace) -> int:
    conn = connect(args)
    conn.execute(
        "INSERT INTO constants (campaign, key, value) VALUES (?, ?, ?) "
        "ON CONFLICT (campaign, key) DO UPDATE SET value = excluded.value",
        (args.campaign, args.key, args.value),
    )
    conn.commit()
    conn.close()
    print(f"constant {args.key} = {args.value} ({args.campaign})")
    return 0


def cmd_constant_list(args: argparse.Namespace) -> int:
    conn = connect(args)
    rows = conn.execute(
        "SELECT key, value FROM constants WHERE campaign = ? ORDER BY key",
        (args.campaign,),
    ).fetchall()
    if not rows:
        print(f"no constants in {args.campaign}")
        return 0
    for row in rows:
        print(f"{row['key']:24} {row['value']}")
    return 0


def cmd_template_list(args: argparse.Namespace) -> int:
    root = render.templates_root(args.templates)
    manifest = render.load_manifest(root)
    print(f"{'TEMPLATE':24} {'KIND':8} {'CHANNEL':8} REQUIRED")
    for name in sorted(manifest["templates"]):
        entry = manifest["templates"][name]
        fields = ", ".join(entry.get("fields", []))
        print(
            f"{name:24} {entry.get('kind', 'lure'):8} "
            f"{entry.get('channel', '-'):8} {fields}"
        )
    return 0


def cmd_template_show(args: argparse.Namespace) -> int:
    root = render.templates_root(args.templates)
    print(render.read_template(root, args.name))
    return 0


def cmd_render(args: argparse.Namespace) -> int:
    root = render.templates_root(args.templates)
    entry = render.template_entry(root, args.template)
    conn = connect(args)
    row = target_row(conn, args.campaign, args.target)
    values = merged_values(conn, args.campaign, row, parse_set(args.set))

    try:
        if entry.get("kind") == "pretext":
            print(json.dumps(render.render_pretext(root, args.template, values), indent=2))
        else:
            print(render.render_text(root, args.template, values))
    except render.GateError as exc:
        print(f"gate: {exc}", file=sys.stderr)
        return 2
    return 0


def cmd_touch_add(args: argparse.Namespace) -> int:
    root = render.templates_root(args.templates)
    entry = render.template_entry(root, args.template)
    channel = args.channel or entry.get("channel") or "email"
    conn = connect(args)
    row = target_row(conn, args.campaign, args.target)
    values = merged_values(conn, args.campaign, row, parse_set(args.set))

    missing = render.gate(root, args.template, values)
    if missing:
        print(f"gate: {args.template}: missing {', '.join(missing)}", file=sys.stderr)
        return 2

    token = secrets.token_hex(16)
    sent_at = args.at or now_iso()
    conn.execute(
        "INSERT INTO touches (target_id, template, channel, lever, token, sent_at) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (row["id"], args.template, channel, args.lever, token, sent_at),
    )
    conn.commit()
    conn.close()

    base = args.base_url.rstrip("/")
    print(f"touch  {args.target}  {channel}/{args.template}  lever={args.lever}")
    print(f"token  {token}")
    print(f"open   {base}/t/{token}.gif")
    print(f"click  {base}/c/{token}")
    print(f"submit {base}/s/{token}")
    print(f"report {base}/r/{token}")
    return 0


def cmd_touch_list(args: argparse.Namespace) -> int:
    conn = connect(args)
    rows = conn.execute(
        "SELECT t.token, t.channel, t.template, t.lever, t.sent_at, t.reported_at, "
        "tg.name AS target FROM touches t JOIN targets tg ON tg.id = t.target_id "
        "WHERE tg.campaign = ? ORDER BY t.sent_at, t.id",
        (args.campaign,),
    ).fetchall()
    if not rows:
        print(f"no touches in {args.campaign}")
        return 0
    for row in rows:
        print(
            f"{row['sent_at']}  {row['target'][:22]:22} {row['channel']:8} "
            f"{row['template']:22} {row['lever']:12} {row['token']}"
        )
    return 0


def cmd_event_add(args: argparse.Namespace) -> int:
    conn = connect(args)
    known = conn.execute("SELECT 1 FROM touches WHERE token = ?", (args.token,)).fetchone()
    if not known:
        print(f"unknown token: {args.token}", file=sys.stderr)
        return 2
    at = args.at or now_iso()
    if args.kind == "report":
        conn.execute(
            "UPDATE touches SET reported_at = COALESCE(reported_at, ?) WHERE token = ?",
            (at, args.token),
        )
    conn.execute(
        "INSERT INTO events (token, kind, at, ip, ua) VALUES (?, ?, ?, ?, ?)",
        (args.token, args.kind, at, "manual", "cli"),
    )
    conn.commit()
    conn.close()
    print(f"event  {args.kind}  {args.token}  {at}")
    return 0


def cmd_report(args: argparse.Namespace) -> int:
    conn = connect(args)
    touches = conn.execute(
        "SELECT t.token, t.channel, t.template, t.lever, t.sent_at, t.reported_at, "
        "tg.name AS target FROM touches t JOIN targets tg ON tg.id = t.target_id "
        "WHERE tg.campaign = ? ORDER BY t.sent_at, t.id",
        (args.campaign,),
    ).fetchall()
    if not touches:
        print(f"no touches in {args.campaign}", file=sys.stderr)
        return 2

    events = conn.execute(
        "SELECT e.token, e.kind, e.at FROM events e "
        "JOIN touches t ON t.token = e.token "
        "JOIN targets tg ON tg.id = t.target_id WHERE tg.campaign = ?",
        (args.campaign,),
    ).fetchall()

    rows = [dict(row) for row in touches]
    firsts = metrics.first_events(events)
    overall = metrics.compute(rows, firsts)
    by_lever = metrics.breakdown(rows, firsts, "lever")
    by_channel = metrics.breakdown(rows, firsts, "channel")

    detail = []
    for row in rows:
        token = row["token"]
        detail.append(
            {
                "target": row["target"],
                "channel": row["channel"],
                "template": row["template"],
                "lever": row["lever"],
                "sent_at": row["sent_at"],
                "click_at": firsts.get((token, "click")),
                "report_at": row["reported_at"] or firsts.get((token, "report")),
            }
        )

    document = report.markdown(args.campaign, overall, by_lever, by_channel, detail)
    if args.out:
        Path(args.out).write_text(document, encoding="utf-8")
        print(f"wrote {Path(args.out).resolve()}")
    else:
        print(document)
    return 0


def cmd_clone(args: argparse.Namespace) -> int:
    from .clone import clone

    try:
        meta = clone(
            args.url,
            args.out,
            keep_scripts=args.keep_scripts,
            form_action=args.form_action,
            max_bytes=args.max_bytes,
            timeout=args.timeout,
        )
    except Exception as exc:  # network, size cap, bad charset — all reported, none swallowed
        print(f"clone failed: {exc}", file=sys.stderr)
        return 1

    print(f"cloned {meta['source']} -> {Path(args.out).resolve()}")
    print(f"  index.html  {meta['bytes_out']} bytes (source {meta['bytes_in']})")
    print(
        f"  assets      {len(meta['assets'])} saved, "
        f"{len(meta['failed'])} left pointing at the source"
    )
    if meta["keep_scripts"]:
        print("  scripts     kept")
    else:
        print(f"  scripts     {meta['stripped_scripts']} stripped")
    print(f"  forms       {meta['forms']} action -> {meta['form_action']}")
    print(f"  serve it    skyfish serve --page {args.out}")
    return 0


def cmd_menu(args: argparse.Namespace) -> int:
    from .menu import run

    return run()


def cmd_wizard(args: argparse.Namespace) -> int:
    from .wizard import run

    return run()


def cmd_tunnel(args: argparse.Namespace) -> int:
    from . import tunnel

    if args.list:
        found = tunnel.available()
        if not found:
            print("no tunneler installed. one of:")
            for name, hint in tunnel.HINTS.items():
                print(f"  {name:12} {hint}")
            return 0
        for name in found:
            print(f"{name:12} {tunnel.HINTS.get(name, '')}")
        return 0

    tool = args.tool
    if not tool:
        found = tunnel.available()
        if not found:
            print("no tunneler installed. one of:", file=sys.stderr)
            for name, hint in tunnel.HINTS.items():
                print(f"  {name:12} {hint}", file=sys.stderr)
            return 2
        tool = found[0]
    return tunnel.start(tool, args.port)


def cmd_lab(args: argparse.Namespace) -> int:
    from . import lab

    return lab.run(
        page=args.page,
        target_port=args.target_port,
        collector_port=args.collector_port,
        lab_dir=args.dir,
        db_path=db_path(args),
    )


def cmd_doclab(args: argparse.Namespace) -> int:
    from . import doclab

    if args.scan:
        result = doclab.scan(args.scan)
        print(doclab.format_scan(result))
        return 0

    if args.write:
        written = doclab.write_samples(args.write)
        for path in written:
            print(path)
        print(f"\n{len(doclab.SAMPLES)} samples + README.txt")
        return 0

    token = args.token or secrets.token_hex(16)
    doclab.run_lab(args.dir, args.port, db_path(args), token, host=args.host)
    return 0


def cmd_serve(args: argparse.Namespace) -> int:
    from .server import serve

    serve(db_path(args), args.host, args.port, args.redirect, args.page, args.quiet)
    return 0


def cmd_export(args: argparse.Namespace) -> int:
    conn = connect(args)
    targets = [
        dict(row)
        for row in conn.execute(
            "SELECT * FROM targets WHERE campaign = ? ORDER BY name", (args.campaign,)
        )
    ]
    touches = [
        dict(row)
        for row in conn.execute(
            "SELECT t.*, tg.name AS target FROM touches t "
            "JOIN targets tg ON tg.id = t.target_id WHERE tg.campaign = ? "
            "ORDER BY t.sent_at, t.id",
            (args.campaign,),
        )
    ]
    events = [
        dict(row)
        for row in conn.execute(
            "SELECT e.* FROM events e JOIN touches t ON t.token = e.token "
            "JOIN targets tg ON tg.id = t.target_id WHERE tg.campaign = ? "
            "ORDER BY e.at",
            (args.campaign,),
        )
    ]
    print(
        json.dumps(
            {"campaign": args.campaign, "targets": targets, "touches": touches, "events": events},
            indent=2,
        )
    )
    return 0


# ------------------------------------------------------------------ parser


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="skyfish",
        description="Social engineering campaign planner, dossier gate, and metrics.",
    )
    parser.add_argument(
        "--db",
        default=None,
        help="campaign database (default: $SKYFISH_DB or ~/.local/share/skyfish/skyfish.db)",
    )
    parser.add_argument("--templates", default=None, help="template root (default: package templates/)")
    parser.add_argument(
        "--banner", action="store_true", help="print the banner before running a command"
    )
    parser.add_argument(
        "--version", action="version", version=f"skyfish {__version__}"
    )
    sub = parser.add_subparsers(dest="cmd", required=False)

    init = sub.add_parser("init", help="create the campaign database")
    init.set_defaults(func=cmd_init)

    target = sub.add_parser("target", help="manage targets")
    target_sub = target.add_subparsers(dest="target_cmd", required=True)

    t_add = target_sub.add_parser("add", help="add or update a target")
    t_add.add_argument("--campaign", required=True)
    t_add.add_argument("--name", required=True)
    for flag, dest, typ in TARGET_ARGS:
        t_add.add_argument(flag, dest=dest, type=typ, default=None)
    t_add.set_defaults(func=cmd_target_add)

    t_list = target_sub.add_parser("list", help="list targets")
    t_list.add_argument("--campaign", required=True)
    t_list.set_defaults(func=cmd_target_list)

    t_show = target_sub.add_parser("show", help="show a full dossier")
    t_show.add_argument("--campaign", required=True)
    t_show.add_argument("--name", required=True)
    t_show.set_defaults(func=cmd_target_show)

    t_check = target_sub.add_parser("check", help="run the dossier gate against every template")
    t_check.add_argument("--campaign", required=True)
    t_check.add_argument("--name", required=True)
    t_check.set_defaults(func=cmd_target_check)

    constant = sub.add_parser("constant", help="campaign-wide template values")
    constant_sub = constant.add_subparsers(dest="constant_cmd", required=True)

    c_set = constant_sub.add_parser("set", help="set a constant")
    c_set.add_argument("--campaign", required=True)
    c_set.add_argument("--key", required=True)
    c_set.add_argument("--value", required=True)
    c_set.set_defaults(func=cmd_constant_set)

    c_list = constant_sub.add_parser("list", help="list constants")
    c_list.add_argument("--campaign", required=True)
    c_list.set_defaults(func=cmd_constant_list)

    template = sub.add_parser("template", help="inspect the template library")
    template_sub = template.add_subparsers(dest="template_cmd", required=True)

    tpl_list = template_sub.add_parser("list", help="list templates")
    tpl_list.set_defaults(func=cmd_template_list)

    tpl_show = template_sub.add_parser("show", help="print a template source")
    tpl_show.add_argument("name")
    tpl_show.set_defaults(func=cmd_template_show)

    render_cmd = sub.add_parser("render", help="render a template for a target")
    render_cmd.add_argument("--campaign", required=True)
    render_cmd.add_argument("--target", required=True)
    render_cmd.add_argument("--template", required=True)
    render_cmd.add_argument("--set", action="append", metavar="KEY=VALUE")
    render_cmd.set_defaults(func=cmd_render)

    touch = sub.add_parser("touch", help="record a contact attempt")
    touch_sub = touch.add_subparsers(dest="touch_cmd", required=True)

    touch_add = touch_sub.add_parser("add", help="log a touch and mint a token")
    touch_add.add_argument("--campaign", required=True)
    touch_add.add_argument("--target", required=True)
    touch_add.add_argument("--template", required=True)
    touch_add.add_argument("--lever", required=True)
    touch_add.add_argument("--channel", default=None)
    touch_add.add_argument("--at", default=None)
    touch_add.add_argument("--base-url", default="http://127.0.0.1:8080")
    touch_add.add_argument("--set", action="append", metavar="KEY=VALUE")
    touch_add.set_defaults(func=cmd_touch_add)

    touch_list = touch_sub.add_parser("list", help="list touches")
    touch_list.add_argument("--campaign", required=True)
    touch_list.set_defaults(func=cmd_touch_list)

    event = sub.add_parser("event", help="record an event manually (phone, in-person)")
    event_sub = event.add_subparsers(dest="event_cmd", required=True)
    event_add = event_sub.add_parser("add", help="record one event")
    event_add.add_argument("--token", required=True)
    event_add.add_argument("--kind", required=True, choices=metrics.KINDS)
    event_add.add_argument("--at", default=None)
    event_add.set_defaults(func=cmd_event_add)

    report_cmd = sub.add_parser("report", help="write the campaign report")
    report_cmd.add_argument("--campaign", required=True)
    report_cmd.add_argument("--out", default=None)
    report_cmd.set_defaults(func=cmd_report)

    serve_cmd = sub.add_parser("serve", help="run the event collector")
    serve_cmd.add_argument("--host", default="127.0.0.1")
    serve_cmd.add_argument("--port", type=int, default=8080)
    serve_cmd.add_argument("--redirect", default=None)
    serve_cmd.add_argument(
        "--page", default=None, help="directory from `clone`, served at /p/<token>"
    )
    serve_cmd.add_argument("--quiet", action="store_true", help="suppress per-request logging")
    serve_cmd.set_defaults(func=cmd_serve)

    clone_cmd = sub.add_parser("clone", help="clone a landing page into a local bundle")
    clone_cmd.add_argument("--url", required=True)
    clone_cmd.add_argument("--out", required=True)
    clone_cmd.add_argument(
        "--keep-scripts", action="store_true", help="keep <script> tags (default: strip)"
    )
    clone_cmd.add_argument("--form-action", default="/s/{{token}}")
    clone_cmd.add_argument("--max-bytes", type=int, default=8_000_000)
    clone_cmd.add_argument("--timeout", type=float, default=15.0)
    clone_cmd.set_defaults(func=cmd_clone)

    export_cmd = sub.add_parser("export", help="dump a campaign as JSON")
    export_cmd.add_argument("--campaign", required=True)
    export_cmd.set_defaults(func=cmd_export)

    menu_cmd = sub.add_parser("menu", help="interactive menu over the same commands")
    menu_cmd.set_defaults(func=cmd_menu)

    wizard_cmd = sub.add_parser("wizard", help="guided campaign setup")
    wizard_cmd.set_defaults(func=cmd_wizard)

    tunnel_cmd = sub.add_parser("tunnel", help="expose the collector through a tunnel")
    tunnel_cmd.add_argument("--port", type=int, default=8080)
    tunnel_cmd.add_argument("--tool", default=None, help="cloudflared, ngrok, or bore")
    tunnel_cmd.add_argument("--list", action="store_true", help="show installed tunnelers")
    tunnel_cmd.set_defaults(func=cmd_tunnel)

    lab_cmd = sub.add_parser("lab", help="local teaching lab: target, clone, collector")
    lab_cmd.add_argument(
        "--page", default="northwind_sso",
        choices=["northwind_sso", "acme_pay", "contoso_vpn"],
    )
    lab_cmd.add_argument("--target-port", type=int, default=8090)
    lab_cmd.add_argument("--collector-port", type=int, default=8080)
    lab_cmd.add_argument("--dir", default="lab")
    lab_cmd.set_defaults(func=cmd_lab)

    doc_cmd = sub.add_parser(
        "doclab", help="malicious-document lab: samples, scanner, local delivery"
    )
    doc_cmd.add_argument("--write", metavar="DIR", help="write the sample set and exit")
    doc_cmd.add_argument("--scan", metavar="FILE", help="scan one file for indicators")
    doc_cmd.add_argument("--dir", default="doclab", help="sample directory (default: doclab)")
    doc_cmd.add_argument("--port", type=int, default=8099)
    doc_cmd.add_argument("--host", default="127.0.0.1")
    doc_cmd.add_argument("--token", default=None, help="reuse a token instead of minting one")
    doc_cmd.set_defaults(func=cmd_doclab)

    return parser


def command_help(parser: argparse.ArgumentParser) -> dict[str, str]:
    """Subcommand name -> help string, in the order they were registered."""
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            return {item.dest: (item.help or "") for item in action._choices_actions}
    return {}


def menu(parser: argparse.ArgumentParser) -> str:
    lines = ["  usage: skyfish <command> [options]", "", "  commands"]
    for name, text in command_help(parser).items():
        lines.append(f"    {name:10} {text}")
    lines += [
        "",
        "  examples",
        "    skyfish init",
        '    skyfish target add --campaign acme --name "Dana Whitfield" --email dana@example.test',
        '    skyfish render --campaign acme --target "Dana Whitfield" --template email_invoice',
        "    skyfish serve --port 8080 --redirect https://example.test/x",
        "",
        "  skyfish <command> --help for flags",
    ]
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.cmd is None:
        print(render_banner())
        print(menu(parser))
        return 0
    if args.banner:
        print(render_banner())
    return int(args.func(args))


if __name__ == "__main__":
    raise SystemExit(main())
