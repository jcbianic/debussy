"""A board's look is the domain's closed lists (`debussy.board.ICONS`, `COLORS`) drawn by the console: every colour a board may take is
a tint of every palette, in both of its modes, and a mark draws each. Where the two sides must agree and neither can see the other. That
every icon is a Lucide icon the console ships is held by core/console/lint/icons.test.mjs, where the console's packages are installed."""

from __future__ import annotations

import re
from pathlib import Path

from debussy.board import COLORS

CONSOLE = Path(__file__).resolve().parents[1] / "console"
CSS = CONSOLE / "app" / "assets" / "css"


def test_every_colour_a_board_may_take_is_a_tint_of_every_palette_in_both_modes():
    palettes = sorted((CSS / "theme" / "palettes").glob("*.css"))
    assert palettes
    for palette in palettes:
        modes = re.findall(r'html(\.dark)?\[data-palette\^?="[\w:-]+"\]\s*\{(.*?)\}', palette.read_text(), re.S)
        assert [bool(dark) for dark, _ in modes] == [False, True], palette.name
        for dark, tokens in modes:
            missing = [t for t in ("on", *COLORS) if f"--sk-tint-{t}:" not in tokens]
            assert missing == [], f"{palette.name}, {'dark' if dark else 'light'}: no --sk-tint-{missing[0]}"


def test_a_mark_draws_every_colour_a_board_may_take():
    drawn = set(re.findall(r'\.mark\[data-tint="([\w-]+)"\]', (CSS / "components" / "base.css").read_text()))
    assert drawn == set(COLORS)
