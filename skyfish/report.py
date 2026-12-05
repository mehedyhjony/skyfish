"""Markdown campaign report."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Mapping, Sequence

from .metrics import Rates


def fmt_seconds(value: float | None) -> str:
    if value is None:
        return "—"
    total = int(round(value))
    if total < 60:
        return f"{total}s"
    if total < 3600:
        return f"{total // 60}m {total % 60:02d}s"
    return f"{total // 3600}h {(total % 3600) // 60:02d}m"


def fmt_rate(value: float) -> str:
    return f"{value * 100:.1f}%"


def _rates_table(label: str, rates: Rates) -> list[str]:
    return [
        f"### {label}",
        "",
        "| Metric | Count | Rate |",
        "| --- | ---: | ---: |",
        f"| Touches sent | {rates.sent} | — |",
        f"| Opened | {rates.opened} | {fmt_rate(rates.open_rate)} |",
        f"| Clicked | {rates.clicked} | {fmt_rate(rates.click_rate)} |",
        f"| Submitted | {rates.submitted} | {fmt_rate(rates.submit_rate)} |",
        f"| Reported | {rates.reported} | {fmt_rate(rates.report_rate)} |",
        "",
    ]


def markdown(
    campaign: str,
    overall: Rates,
    by_lever: Mapping[str, Rates],
    by_channel: Mapping[str, Rates],
    detail: Sequence[Mapping[str, Any]],
) -> str:
    generated = datetime.now(timezone.utc).isoformat(timespec="seconds")
    lines: list[str] = [
        f"# skyfish — campaign report: {campaign}",
        "",
        f"Generated: {generated}",
        "",
        "Report rate is the primary control metric: a target who reports inside the",
        "engagement window has exercised the detection path. Click rate without a",
        "report rate is a headline, not a finding.",
        "",
    ]

    lines += _rates_table("Overall", overall)
    lines += [
        "### Timing",
        "",
        "| Metric | Median |",
        "| --- | ---: |",
        f"| Time to first click | {fmt_seconds(overall.median_click_s)} |",
        f"| Time to first report | {fmt_seconds(overall.median_report_s)} |",
        "",
    ]

    for title, group in (("By lever", by_lever), ("By channel", by_channel)):
        lines += [
            f"## {title}",
            "",
            "| Group | Sent | Clicked | Submitted | Reported | Click rate | Report rate |",
            "| --- | ---: | ---: | ---: | ---: | ---: | ---: |",
        ]
        for name, rates in group.items():
            lines.append(
                f"| {name} | {rates.sent} | {rates.clicked} | {rates.submitted} | "
                f"{rates.reported} | {fmt_rate(rates.click_rate)} | "
                f"{fmt_rate(rates.report_rate)} |"
            )
        lines.append("")

    lines += [
        "## Per target",
        "",
        "| Target | Channel | Template | Lever | Sent | First click | First report |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for row in detail:
        lines.append(
            f"| {row['target']} | {row['channel']} | {row['template']} | "
            f"{row['lever']} | {row['sent_at']} | {row['click_at'] or '—'} | "
            f"{row['report_at'] or '—'} |"
        )
    lines.append("")
    return "\n".join(lines)
