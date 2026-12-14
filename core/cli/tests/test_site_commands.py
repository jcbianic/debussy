"""The commands the site shows are the CLI's own: each `<code>debussy …</code>` of the home page and of Get started names a command
that exists, with options it has (criterion 6 of card 324, kept as a permanent test rather than a check done once).

The pages are read as the reader sees them: `cd … &&` dropped, entities resolved, the made-up value of a placeholder kept as a plain word.
"""

import re
import shlex
from html import unescape
from pathlib import Path
from typing import Any

import pytest

from debussy_cli import app as debussy

SRC = Path(__file__).resolve().parents[3] / "site" / "src"
PAGES = [
    "body-2.html",
    "docs/get-started.html",
    "docs/review.html",
    "docs/board-file.html",
    "docs/agents.html",
    "docs/day-to-day.html",
    "docs/limits.html",
]
CODE = re.compile(
    r"<code>((?:cd \S+ &amp;&amp; )?debussy [^<]*(?:<span[^>]*>[^<]*</span>[^<]*)*)</code>", re.S
)  # a word alone, `debussy`, names the command, not a line


def commands_of(page: str) -> list[str]:
    """Each `debussy …` line of a page: tags (a placeholder's span) removed, entities resolved, `cd … &&` dropped."""
    html = (SRC / page).read_text(encoding="utf-8")
    lines = [unescape(re.sub(r"<[^>]+>", "", m)) for m in CODE.findall(html)]
    return [re.sub(r"^cd \S+ && ", "", line) for line in lines]


def command_of(line: str) -> tuple[Any, list[str]]:  # typer's own click: a command, a group of commands
    """Walk the command tree down the words of the line; the command reached, and the words left (its options and values)."""
    words = shlex.split(line)
    assert words[0] == "debussy", line
    name, rest = words[1], words[2:]
    assert name in debussy.TABLE, f"`debussy {name}` is not a command: {line}"
    command = debussy.load(name)
    while hasattr(command, "commands") and rest and not rest[0].startswith("-"):
        sub = command.commands.get(rest[0])
        assert sub is not None, f"`{rest[0]}` is not a command of `debussy {name}`: {line}"
        command, rest = sub, rest[1:]
    return command, rest


@pytest.mark.proves("324:C6")
def test_every_page_that_shows_commands_is_read():
    for page in PAGES:
        assert commands_of(page), f"{page}: no <code>debussy …</code> found"


@pytest.mark.parametrize("page", PAGES)
@pytest.mark.proves("324:C6")
def test_each_command_of_the_site_exists_and_takes_the_options_it_is_given(page):
    for line in commands_of(page):
        command, rest = command_of(line)
        known = {opt for p in command.params for opt in (*p.opts, *p.secondary_opts)} | {"--help", "-h"}
        given = {w.split("=")[0] for w in rest if w.startswith("-")}
        assert given <= known, f"{line}: {sorted(given - known)} not an option of `{command.name}`"
