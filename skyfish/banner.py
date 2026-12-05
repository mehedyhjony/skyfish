"""Startup banner: five-row block font, ASCII only, colour when on a TTY."""

from __future__ import annotations

import os
import sys

from . import __version__

# Each glyph is five rows of five columns; render_word() pads and joins so the
# letters stay aligned regardless of which subset of the alphabet is used.
FONT = {
    "S": ("#####", "#    ", "#### ", "    #", "#####"),
    "K": ("#   #", "#  # ", "###  ", "#  # ", "#   #"),
    "Y": ("#   #", " # # ", "  #  ", "  #  ", "  #  "),
    "F": ("#####", "#    ", "#### ", "#    ", "#    "),
    "I": ("#####", "  #  ", "  #  ", "  #  ", "#####"),
    "H": ("#   #", "#   #", "#####", "#   #", "#   #"),
}

TAGLINE = "social engineering campaign planner / authorized engagements only"
CYAN = "\x1b[36m"
DIM = "\x1b[2m"
RESET = "\x1b[0m"


def render_word(word: str) -> list[str]:
    rows = [""] * 5
    letters = word.upper()
    for index, char in enumerate(letters):
        glyph = FONT.get(char)
        if glyph is None:
            raise KeyError(f"no glyph for {char!r}")
        tail = " " if index < len(letters) - 1 else ""
        for row in range(5):
            rows[row] += glyph[row] + tail
    return [row.rstrip() for row in rows]


def render_banner(color: bool | None = None) -> str:
    if color is None:
        color = sys.stdout.isatty() and os.environ.get("NO_COLOR") is None
    art = render_word("SKYFISH")
    width = max(len(line) for line in art)
    if color:
        art = [f"{CYAN}{line}{RESET}" for line in art]
        rule = f"{DIM}{'-' * width}{RESET}"
    else:
        rule = "-" * width
    body = "\n".join(art)
    return f"\n{body}\n{rule}\n  skyfish {__version__}  {TAGLINE}\n"
