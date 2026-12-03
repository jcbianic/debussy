"""brand: the moon `debussy start` opens on, on a terminal.

    banner()    the drawing, then the word, centred; the word alone when the terminal is narrow or the drawing is out of reach

The drawing is `clair-de-lune.72.txt` in the console's assets (`app/assets/brand`): a file is a run of images, each a line `@<name>` and its
rows; the terminal reads `still`. The moon opens to the left (lit on the right) like the sign, with a wake that narrows under the
horizon: see `site/brand/logo/README.md`. It writes no escape code, so `NO_COLOR` and `TERM=dumb` have nothing to strip, and nothing at all
when stdout is not a terminal (a script reads the CLI's output). A drawing never fails a start."""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

import typer

from debussy_cli import stack

WORD = "debussy"
WIDTH = 72  # the drawing's widest row; narrower than this, the word alone
CHECKOUT = Path(__file__).parents[2] / "console"  # the console in a checkout; in a wheel it is `stack.SHIPPED`
DRAWING = Path("app/assets/brand/clair-de-lune.72.txt")


def banner() -> None:
    """The brand on a terminal; nothing when stdout is redirected."""
    if not sys.stdout.isatty():
        return
    cols = shutil.get_terminal_size().columns
    still = _still() if cols >= WIDTH else None
    if still is None:
        typer.echo(WORD)
        return
    shift = " " * ((min(cols, 80) - WIDTH) // 2)
    typer.echo("\n".join(shift + row if row else "" for row in still))
    typer.echo(shift + " " * ((WIDTH - len(WORD) + 1) // 2) + WORD)


def _still() -> list[str] | None:
    """The rows of the image `still`, or None when no drawing can be read."""
    for root in (stack.SHIPPED, CHECKOUT):
        try:
            text = (root / DRAWING).read_text(encoding="ascii")
        except OSError, ValueError:
            continue
        _, _, after = text.partition("@still\n")
        return after.split("\n@")[0].split("\n")[:-1] or None  # up to the next image; the last line break leaves an empty row
    return None
