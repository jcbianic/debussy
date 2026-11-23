"""files: where the boards' definitions are written, one TOML file each, `<folder>/<id>.toml`. The folder is the instance's
`boards/` (its repository versions them, the Director edits them; `debussy.board.wire`).

    files.read("self")          # its text, or None when there is no file (INVALID when it is no UTF-8 text)
    files.write("self", text)   # the folder made if needed
    files.delete("self")        # the file gone
    files.ids()                 # the boards that have a file, by name"""

from __future__ import annotations

import re
from pathlib import Path

from debussy.kernel.errors import invalid
from debussy.library import Declared, Upstream

FOLDER = "boards"  # in the instance's repository
SUFFIX = ".toml"
SOURCE = "boards"  # in a library: `boards/<word>.toml`
LIMIT = 256 * 1024  # a board's file is some KB
WORD = re.compile(r"[a-z0-9][a-z0-9_-]{0,39}")


def checked_word(word: str) -> str:
    """`word` as the name of a board a library offers (the file's stem); INVALID otherwise."""
    if not WORD.fullmatch(word):
        raise invalid("BAD_BOARD", f"{word!r} n'est pas un mot de board (minuscules, chiffres, - et _, sans dossier)")
    return word


def offers(root: Path) -> dict[str, Path]:
    """The boards a source's folder offers in `boards/`, by word (pure reading of a folder)."""
    here = root / SOURCE
    return {f.stem: f for f in sorted(here.glob(f"*{SUFFIX}")) if f.is_file() and WORD.fullmatch(f.stem)} if here.is_dir() else {}


def declared(up: Upstream) -> Declared:
    """The kind `board` declared on `up`: what a source offers of it is counted there, whoever asks (copied, never pinned in place)."""
    return up.declare(
        "board",
        check=lambda name: name,  # a line names the board by its emitted id, not a word
        only="seul le Directeur tire un board dans l'instance (ADR 0092, D5)",
        offered=offers,
        looks_for="board (boards/)",
    )


class BoardFiles:
    def __init__(self, folder: Path):
        self.folder = folder

    def path(self, id: str) -> Path:
        return self.folder / f"{id}{SUFFIX}"

    def read(self, id: str) -> str | None:
        try:
            return self.path(id).read_text(encoding="utf-8")
        except FileNotFoundError:
            return None
        except UnicodeDecodeError as e:
            raise invalid("ENCODING", f"ce fichier n'est pas du texte UTF-8 (octet {e.start}) : un board s'écrit en TOML, en UTF-8") from e

    def write(self, id: str, text: str) -> None:
        self.folder.mkdir(parents=True, exist_ok=True)
        self.path(id).write_text(text, encoding="utf-8")

    def delete(self, id: str) -> None:
        """Its file gone (none there: nothing to do): else the pass registers the board again."""
        self.path(id).unlink(missing_ok=True)

    def ids(self) -> list[str]:
        if not self.folder.is_dir():
            return []
        return sorted(p.stem for p in self.folder.glob(f"*{SUFFIX}") if p.is_file())
