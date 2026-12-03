"""media: where a brick keeps the files deposited on what it holds, outside any session's folder (a session's worktree may go, a
file stays): `<root>/<key>/[<under>/]<uid>-<name>`, one file per deposit, never rewritten. The root is the brick's (`<runtime>/media/<brick>`:
the Card brick's is `<runtime>/media/cards`), the key a number of its own (a card's).

    media = Media(settings.runtime / "media" / "cards")
    media.keep(12, Path("demo.gif"))   # the file copied; its name where it is kept
    media.keep(12, Path("a.md"), under="framing")   # the same, in a folder of one level (`framing/<uid>-a.md`)
    media.write(12, "a.png", data)     # bytes received rather than a file; the same
    media.path(12, name)               # where it is
    media.clear(12)                    # the whole folder of a key gone
    media.drop(12, name)               # gone: a deposit refused after its copy, or pruned (a name `keep` or `write` made: one or two segments, never a way out)
    read_text(file)                    # a file read as text: not found when it is not there, invalid when it cannot be read as UTF-8"""

from __future__ import annotations

import re
import shutil
import uuid
from collections.abc import Callable
from pathlib import Path

from debussy.kernel.errors import invalid, not_found

_UNSAFE = re.compile(r"[^A-Za-z0-9._-]+")
NAME_MAX = 80


class Media:
    def __init__(self, root: Path):
        self._root = root

    def keep(self, key: int | str, source: Path, under: str = "") -> str:
        """`source` copied among the files of `key`, under a name no other deposit has; that name. `under`: a folder of one level
        to keep it in (sanitised as a file name is), the name then `<under>/<uid>-<name>`."""
        if not source.is_file():
            raise not_found("FILE", f"pas de fichier {source}")
        return self._put(key, source.name, lambda to: shutil.copyfile(source, to), str(source), under)

    def write(self, key: int | str, name: str, data: bytes, under: str = "") -> str:
        """`data` kept among the files of `key` as `name` would be by `keep`; the name it is kept under."""
        return self._put(key, name, lambda to: to.write_bytes(data), name, under)

    def _put(self, key: int | str, name: str, put: Callable[[Path], object], shown: str, under: str) -> str:
        folder = _UNSAFE.sub("-", under)[-NAME_MAX:]
        if under and folder.strip(".") == "":
            raise invalid("FILE", f"un dossier de rangement sans point ni vide, pas {under!r}")
        kept = f"{uuid.uuid4().hex[:12]}-{_UNSAFE.sub('-', name)[-NAME_MAX:]}"
        if folder:
            kept = f"{folder}/{kept}"
        try:
            self.path(key, kept).parent.mkdir(parents=True, exist_ok=True)
            put(self.path(key, kept))
        except OSError as e:
            raise invalid("FILE", f"{shown} : {e.strerror}") from None
        return kept

    def path(self, key: int | str, name: str) -> Path:
        return self._root / str(key) / name

    def clear(self, key: int | str) -> None:
        """Every file of `key` gone, with its folder: what a deleted owner leaves nothing of."""
        shutil.rmtree(self._root / str(key), ignore_errors=True)

    def drop(self, key: int | str, name: str) -> None:
        """The file `name` of `key` gone. A name is one `keep` or `write` made: `<uid>-<name>`, or `<under>/<uid>-<name>`. An empty
        segment, `.`, `..`, a separator of another kind, an absolute path or a third level would reach beyond the folder, and is refused."""
        parts = name.split("/")
        if len(parts) > 2 or any(p in ("", ".", "..") for p in parts) or "\\" in name:
            raise invalid("FILE", f"un nom de fichier du dossier de {key}, pas {name!r}")
        self.path(key, name).unlink(missing_ok=True)


def read_text(file: Path) -> str:
    """A file a brick was handed or kept (a deposit's manifest, a recap), read as text."""
    try:
        return file.read_text(encoding="utf-8")
    except FileNotFoundError:
        raise not_found("FILE", f"pas de fichier {file}") from None
    except (OSError, UnicodeDecodeError) as e:
        raise invalid("FILE", f"{file} : {e}") from None
