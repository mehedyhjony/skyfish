"""End-to-end demo against a throwaway database.

Run with: make demo   (or: python3 scripts/demo.py)
"""

from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DB = Path(tempfile.gettempdir()) / "skyfish-demo.db"

CONSTANTS = {
    "sender_name": "M. Reyes",
    "sender_org": "Northwind",
    "sender_title": "Accounts Payable",
    "system_name": "ledger migration",
    "deadline": "14:00",
    "action_url": "https://example.test/x",
    "invoice_ref": "4471",
    "reason_line": "The ledger line is waiting on your sign-off.",
    "extension": "4412",
}


def run(*args: str) -> None:
    env = {**os.environ, "SKYFISH_DB": str(DB)}
    result = subprocess.run(
        [sys.executable, "-m", "skyfish", *args],
        cwd=ROOT,
        env=env,
        capture_output=True,
        text=True,
    )
    sys.stdout.write(result.stdout)
    if result.returncode != 0:
        sys.stderr.write(result.stderr)
        raise SystemExit(result.returncode)


def main() -> int:
    if DB.exists():
        DB.unlink()
    for suffix in ("-wal", "-shm"):
        sidecar = DB.with_name(DB.name + suffix)
        if sidecar.exists():
            sidecar.unlink()

    run("init")
    run(
        "target", "add", "--campaign", "acme", "--name", "Dana Whitfield",
        "--preferred-name", "Dana", "--email", "dana@example.test",
        "--phone", "+44 7700 900001", "--title", "Support Analyst",
        "--team", "Service Desk", "--manager", "R. Okonjo",
        "--tools", "Okta, Jira", "--timezone", "Europe/London",
        "--hours", "09:00-17:30", "--employee-id", "E4412",
        "--office", "Leeds", "--start-date", "2023-04-11",
    )
    for key, value in CONSTANTS.items():
        run("constant", "set", "--campaign", "acme", "--key", key, "--value", value)

    run("target", "check", "--campaign", "acme", "--name", "Dana Whitfield")
    run("render", "--campaign", "acme", "--target", "Dana Whitfield", "--template", "email_invoice")
    run(
        "touch", "add", "--campaign", "acme", "--target", "Dana Whitfield",
        "--template", "email_invoice", "--lever", "urgency",
    )
    run("report", "--campaign", "acme")
    print(f"\ndemo database: {DB}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
