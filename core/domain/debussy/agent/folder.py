"""folder: the instance's `agents/` folder, read once until it changes. The console reads the agents again and again (the page
Organisation, the names of the agents its other pages show), and each read named the files and parsed them all, some several times: the
folder now lists its files again only when its own mtime moved, and a file is parsed again only when its mtime or its size did. What
changed in the last seconds is read every time: a file system stamps coarsely, and an edit in the same tick as the read before must not
be missed.

    Folder(path, runtime, written)  over `agents/` (None: no instance) and the runtime, where its lock is
    .stems()                      the names of its `*.toml` files, sorted
    .read(stem, parse)            what `parse(path, text)` makes of `<stem>.toml` (None: no such file), its result or its error kept
    .write(stem, keys)            the one door that writes an agent's file: its `keys` set in one write (`identity.with_keys`), under the
                                  `flock` of `<runtime>/agents.lock`, read back by the grammar, then by a temporary file and a `replace`"""

from __future__ import annotations

import fcntl
import os
import stat
import time
import tomllib
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

from debussy.agent import identity
from debussy.kernel.errors import invalid, not_found

type Value = str | Sequence[str] | None

RACY_NS = 2_000_000_000  # what changed less than this ago is read again: the file system's tick is coarser than its stamp


class Folder:
    def __init__(self, path: Path | None, runtime: Path | None = None, written: Callable[[Path], Path] = lambda path: path):
        self._path = path
        self._written = written  # where a write goes: the draft's copy of `path` (the same folder when there is no draft)
        self._runtime = runtime
        self._stems: tuple[int, list[str]] | None = None
        self._read: dict[tuple[str, Callable[[Path, str], Any]], tuple[tuple[int, int], Any, BaseException | None]] = {}

    def stems(self) -> list[str]:
        """The names of the folder's `*.toml` files, sorted; listed again when the folder's mtime moved (a file added, removed, renamed)."""
        if self._path is None:
            return []
        try:
            at = self._path.stat().st_mtime_ns
        except OSError:
            self._stems = None
            return []
        if self._stems is not None and self._stems[0] == at:
            return list(self._stems[1])
        stems = sorted(f.stem for f in self._path.glob("*.toml"))
        self._stems = (at, stems) if _settled(at) else None
        return list(stems)

    def read[T](self, stem: str, parse: Callable[[Path, str], T]) -> T | None:
        """What `parse` makes of `<stem>.toml`, given its path and its text; None when there is no such file. Its result, or the error
        it raised, is kept while the file's mtime and size stay; an error kept is raised again, its traceback dropped."""
        if self._path is None:
            return None
        path = self._path / f"{stem}.toml"
        try:
            st = path.stat()
        except OSError:
            st = None
        if st is None or not stat.S_ISREG(st.st_mode):
            self._forget(stem)
            return None
        seen, key = (st.st_mtime_ns, st.st_size), (stem, parse)
        kept = self._read.get(key)
        if kept is None or kept[0] != seen:
            try:
                kept = (seen, parse(path, path.read_text()), None)
            except FileNotFoundError:
                self._forget(stem)
                return None
            except Exception as e:
                kept = (seen, None, e)
            if _settled(st.st_mtime_ns):
                self._read[key] = kept
            else:
                self._read.pop(key, None)
        if kept[2] is not None:
            raise kept[2].with_traceback(None)
        result: T = kept[1]
        return result

    def write(self, stem: str, keys: Mapping[str, Value | Callable[[str], Value]]) -> None:
        """Sets `keys` in `<stem>.toml` in one write, under the agents' lock (two processes write these files: the gateway and a CLI, and
        two writers lose no key). The text is read, changed (`identity.with_keys`) and read back by `identity.parse` before anything is
        written: a file the grammar refuses never reaches the disk (INVALID `BAD_AGENT`). It is written to `.<stem>.toml.tmp` of the same
        folder, removed when anything fails, then replaced; the file is read again at once. NOT_FOUND (`NO_FILE`) when there is none.
        A value may be a function of the text read under the lock (`skills_of(text)` completed): a change of what the file holds is
        then made on what it holds now, not on what it held when the caller looked."""
        if self._path is None or self._runtime is None:
            raise not_found("NO_FILE", f"agents/{stem}.toml n'existe pas")
        self._runtime.mkdir(parents=True, exist_ok=True)
        path = self._written(self._path) / f"{stem}.toml"
        with (self._runtime / "agents.lock").open("w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            try:
                text = path.read_text()
            except FileNotFoundError:
                raise not_found(
                    "NO_FILE", f"agents/{stem}.toml n'existe pas : tirez d'abord le template de l'agent, ou écrivez son fichier"
                ) from None
            new = identity.with_keys(text, {k: v(text) if callable(v) else v for k, v in keys.items()})
            try:
                identity.parse(stem, tomllib.loads(new), str(path))
            except tomllib.TOMLDecodeError as e:
                raise invalid("BAD_AGENT", f"{path} : {e}") from None
            tmp = path.with_name(f".{stem}.toml.tmp")
            try:
                tmp.write_text(new)
                os.replace(tmp, path)
            except BaseException:
                tmp.unlink(missing_ok=True)
                raise
            self._forget(stem)
            self._stems = None

    def _forget(self, stem: str) -> None:
        for key in [k for k in self._read if k[0] == stem]:
            del self._read[key]


def _settled(mtime_ns: int) -> bool:
    """Whether a stamp is old enough to trust: nothing written since can share its tick."""
    return time.time_ns() - mtime_ns > RACY_NS
