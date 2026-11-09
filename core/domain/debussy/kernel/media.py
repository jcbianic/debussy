"""media: where a brick keeps the files deposited on what it owns, outside any session's folder (a session's worktree may go, a file
stays): `<root>/<owner>/<uid>-<name>`, one file per deposit, never rewritten. The root is the brick's (`<runtime>/media/<brick>`: the
Card brick's is `<runtime>/media/cards`), the owner a number of its own (a card's).

    media = Media(settings.runtime / "media" / "cards")
    media.keep(12, Path("demo.gif"))   # the file copied; its name where it is kept
    media.path(12, name)               # where it is
    media.drop(12, name)               # gone: a deposit refused after its copy"""

from __future__ import annotations

import re
import shutil
import uuid
from pathlib import Path

from debussy.kernel.errors import invalid, not_found

_UNSAFE = re.compile(r"[^A-Za-z0-9._-]+")
NAME_MAX = 80


class Media:
    def __init__(self, root: Path):
        self._root = root

    def keep(self, owner: int, source: Path) -> str:
        """`source` copied among the owner's files, under a name no other deposit has; that name."""
        if not source.is_file():
            raise not_found("FILE", f"pas de fichier {source}")
        name = f"{uuid.uuid4().hex[:12]}-{_UNSAFE.sub('-', source.name)[-NAME_MAX:]}"
        try:
            (self._root / str(owner)).mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, self.path(owner, name))
        except OSError as e:
            raise invalid("FILE", f"{source} : {e.strerror}") from None
        return name

    def path(self, owner: int, name: str) -> Path:
        return self._root / str(owner) / name

    def drop(self, owner: int, name: str) -> None:
        self.path(owner, name).unlink(missing_ok=True)
