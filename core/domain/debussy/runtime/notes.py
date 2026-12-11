"""notes: what a version asks of the instance (card 455, ADR 0064). Behind `Runtime.notes`.

A note is one gesture an instance owes to a version: a form that version stopped reading, a file to move, a key renamed. The notes are a
datum of the package, `notes.toml` beside this file, written in the pull request that breaks the form and shipped with the version (no
release of the repository carries them). The file is cumulative: the one of a version holds every note up to it.

    [[note]]
    version = "0.3.0-nightly.1"     # the first version, in the order of versions, above every one that still reads the form: not the one
    title = "…"                     # it was merged in. A stable that came before the nightlies that broke the form sorts above them
    text = '''…'''                  # (`update.key`), so the nightly's number would hide the note from it
                                    # markdown for an agent: what is refused and how, the gestures one by one, how to check

    select(notes, since, until)     # the notes with `since < version <= until`, oldest first; BAD_VERSION when a bound is no version
    shipped()                       # the notes of this package's file, as it says them
"""

from __future__ import annotations

import tomllib
from collections.abc import Callable
from importlib import resources
from pathlib import Path

from debussy.git import file_at_tag
from debussy.kernel.errors import invalid, not_found
from debussy.kernel.instance import tagged
from debussy.kernel.views import View
from debussy.runtime.update import key


class Note(View):
    version: str
    title: str
    text: str


class UpdateNotes(View):
    running: str
    since: str  # the version the instance is at: its notes are done
    until: str  # the version it goes to
    notes: list[Note]
    partial: str = ""  # what could not be read, said; empty when nothing is missing


def version(v: str) -> str:
    """A bound as a tag says it (`v0.3.0-nightly.1` is `0.3.0-nightly.1`); BAD_VERSION when it is no version."""
    v = tagged(v.strip().removeprefix("v"))
    try:
        key(v)
    except ValueError:
        raise invalid("BAD_VERSION", f"{v!r} n'est pas une version (0.2.0, 0.3.0-nightly.1)") from None
    return v


def parse(text: str) -> list[Note]:
    notes = [Note(**{**n, "version": version(n.get("version", ""))}) for n in tomllib.loads(text).get("note", [])]
    return sorted(notes, key=lambda n: key(n.version))


def shipped_text() -> str:
    return resources.files("debussy.runtime").joinpath("notes.toml").read_text(encoding="utf-8")


def select(notes: list[Note], since: str, until: str) -> list[Note]:
    if key(since) > key(until):
        raise invalid("BAD_VERSION", f"de {since} à {until} : la version de départ est au-dessus de celle d'arrivée")
    return [n for n in notes if key(since) < key(n.version) <= key(until)]


FILE = "core/domain/debussy/runtime/notes.toml"  # where the upstream's repository keeps the file
LIMIT = 1_000_000  # bytes: a notes file is text, never a megabyte


def tag_reader(url: str, cache: Path) -> Callable[[str], str]:
    """`read(version)`: the text of the notes file at the tag `v<version>` of the repository at `url` (the module Git, a partial copy in
    `cache`); NOT_FOUND (UPSTREAM) when the remote does not answer or that tag holds no such file."""

    def read(v: str) -> str:
        found = file_at_tag(url, f"v{v}", FILE, cache, LIMIT)
        if found is None:
            raise not_found("UPSTREAM", f"{url}: le tag v{v} ne porte pas {FILE}")
        return found.decode("utf-8")

    return read
