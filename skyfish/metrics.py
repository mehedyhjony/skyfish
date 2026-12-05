"""Campaign metrics: rates, timing, and breakdowns by lever and channel.

Pure functions over row mappings so the same code serves the CLI, the report
writer, and the test suite.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from statistics import median
from typing import Any, Iterable, Mapping, Sequence

KINDS = ("open", "click", "submit", "report")


@dataclass(frozen=True)
class Rates:
    sent: int
    opened: int
    clicked: int
    submitted: int
    reported: int
    open_rate: float
    click_rate: float
    submit_rate: float
    report_rate: float
    median_click_s: float | None
    median_report_s: float | None


def parse_ts(value: str) -> datetime:
    stamp = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
    if stamp.tzinfo is None:
        stamp = stamp.replace(tzinfo=timezone.utc)
    return stamp


def first_events(events: Iterable[Mapping[str, Any]]) -> dict[tuple[str, str], str]:
    """Earliest timestamp per (token, kind). Repeat clicks do not inflate counts."""
    first: dict[tuple[str, str], str] = {}
    for row in events:
        key = (str(row["token"]), str(row["kind"]))
        at = str(row["at"])
        current = first.get(key)
        if current is None or at < current:
            first[key] = at
    return first


def compute(
    touches: Sequence[Mapping[str, Any]],
    firsts: Mapping[tuple[str, str], str],
) -> Rates:
    sent = len(touches)
    opened = clicked = submitted = reported = 0
    click_gaps: list[float] = []
    report_gaps: list[float] = []

    for row in touches:
        token = str(row["token"])
        sent_at = parse_ts(row["sent_at"])

        if (token, "open") in firsts:
            opened += 1
        if (token, "click") in firsts:
            clicked += 1
            click_gaps.append(
                (parse_ts(firsts[(token, "click")]) - sent_at).total_seconds()
            )
        if (token, "submit") in firsts:
            submitted += 1

        reported_at = row.get("reported_at") or firsts.get((token, "report"))
        if reported_at:
            reported += 1
            report_gaps.append((parse_ts(reported_at) - sent_at).total_seconds())

    def rate(count: int) -> float:
        return count / sent if sent else 0.0

    return Rates(
        sent=sent,
        opened=opened,
        clicked=clicked,
        submitted=submitted,
        reported=reported,
        open_rate=rate(opened),
        click_rate=rate(clicked),
        submit_rate=rate(submitted),
        report_rate=rate(reported),
        median_click_s=median(click_gaps) if click_gaps else None,
        median_report_s=median(report_gaps) if report_gaps else None,
    )


def breakdown(
    touches: Sequence[Mapping[str, Any]],
    firsts: Mapping[tuple[str, str], str],
    key: str,
) -> dict[str, Rates]:
    groups: dict[str, list[Mapping[str, Any]]] = {}
    for row in touches:
        groups.setdefault(str(row[key]), []).append(row)
    return {name: compute(rows, firsts) for name, rows in sorted(groups.items())}
