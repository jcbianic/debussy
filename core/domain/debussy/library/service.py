"""library.service: what an instance pulls from a repository, and keeps there (ADR 0077, ADR 0088). It hides Git, the copies kept in the runtime,
the lockfile and the versions; it does not know what an item is: the library hands it the rule a name follows and, when a source is
plugged, the check of what the source holds. Only the Director writes: the rule is held here, once.

    Upstream(file, home, fetch=, refresh=)    over the lockfile (None: no instance) and the runtime folder `library/` that keeps the copies (`sources/`)
                                    and the downloads (`pulled/`): one for the instance, shared by every kind
    .declare(kind, check=, only=, offered=, looks_for=)   the upstream of one kind: the `kind` of the lines it writes, the rule
                                    `check` gives a name and what is said (`only`) to whoever is not the Director; `offered(root)`
                                    the items a source's folder holds of that kind and `looks_for` how a refusal names them; it has the verbs below
    .offered(first=False, source="")    the `Offer`s of the sources plugged, in order (`first`: a name an earlier source offered is not taken
                                    again; `source`: that one alone, NOT_FOUND (NO_SOURCE) when it is not plugged)
    .stale(name, caller)            the Line of `name` whose source's copy holds another version of its path: REFUSED (DIRECTOR),
                                    REFUSED (NO_INSTANCE), NOT_FOUND (NO_<KIND>), REFUSED (CURRENT) when nothing moved
    .keep(name, caller)             `stale`, then the line placed at the version the source's copy holds (the file left as it is)
    .offers(ref)                    what a source's copy offers, `{kind: n}` for each kind declared with `offered` (0 when none)
    .director(caller)               REFUSED (DIRECTOR) unless the Director
    .writable()                     REFUSED (NO_INSTANCE) when there is no lockfile to write; its path otherwise
    .refs(); .lines(); .edit(change)    the sources plugged, in order, and the lines pulled; the one write of the lockfile, under a lock
    .plug(source, caller, fit)      a source plugged: copied, held to its default branch and to its folder, then `fit(root)` (None, or why
                                    the source is no use); written only then
    .unplug(ref, caller, busy)      a source unplugged, its copy and its lines with it (the made-own stay), but not while `busy` names lines
    .refresh(ref, caller)           the copies read again (one, or each when `ref` is empty)
    .copy(ref); .root(ref); .head(ref); .commit(ref)    where a source's copy is, the folder of it the source is limited to (None when
                                    there is none), the version it holds and that version as shown
    .at(line)                       the folder of a line at its version, downloaded when it is not there yet; None when it cannot be
    .shown(line)                    that folder when it is there, else the line's path in the source's copy, to show
    .local(line, file)              a file of a line's folder where it already is (its kept folder, else the source's copy at its version), never
                                    downloaded; None when nothing says it
    .moved(line)                    the version the source holds when the line's path differs there, as shown; empty otherwise
    .changes(line)                  the files that differ between the line's version and the source's
    .blob(ref, path, limit)         a file of a source's copy at the version it holds, as (version, bytes); INVALID (TOO_BIG) over `limit`;
                                    NOT_FOUND (UPSTREAM) when the copy cannot say

Each kind is declared by its owner: `Library` (`agent/library.py`), `Avatars`, `Personas` and `Templates` (Agent's), `Boards` (`board/files.py`)
and `Copied` (`instance/copied.py`). `build.py` builds the instance's `Upstream` with `wire(settings)` and hands it to Agent, Board and the instance module."""

from __future__ import annotations

import contextlib
import fcntl
import os
import shutil
from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from pathlib import Path

from debussy import git
from debussy.kernel.caller import Caller, is_director
from debussy.kernel.errors import DomainError, invalid, not_found, refused
from debussy.library import model as lockfile
from debussy.library.model import Line, Source, is_folder, parse_source, slug

SHORT = 7  # a version as shown
Change = Callable[[list[str], list[Line]], tuple[list[str], list[Line]]]  # the sources and lines now -> the sources and lines to keep


def _within(copy: Path, folder: str) -> Path | None:
    """`folder` of `copy` when it is a folder and, links followed, stays inside the copy; None otherwise (a committed link out of the copy
    is no folder of the library)."""
    root = copy / folder
    return root if root.is_dir() and root.resolve().is_relative_to(copy.resolve()) else None


@dataclass(frozen=True)
class Offer:
    """An item a plugged source offers: its `name` (the last segment of the key the kind gave: an instance is flat), the `source` ref,
    its `path` in the source's copy (posix) and the `file` itself (absolute)."""

    name: str
    source: str
    path: str
    file: Path


class Upstream:
    """The lockfile, the copies and the downloads of the instance, shared by every kind."""

    def __init__(
        self,
        file: Path | None,
        home: Path,
        *,
        fetch: Callable[[str, Path], None] | None = None,
        refresh: Callable[[Path], None] | None = None,
    ):
        self.file, self.home = file, home
        self._migrate()
        self.fetch, self.refresh = fetch or git.clone, refresh or git.update
        self._offered: dict[str, tuple[Callable[[Path], Mapping[str, Path]], str]] = {}  # by kind, in the order declared

    def _migrate(self) -> None:
        """The copies and downloads kept under `runtime/skills/` before the library moved to `runtime/library/`: each folder is renamed
        there, atomically, when the target is absent. Whoever loses a race ignores the failure; nothing is deleted."""
        old = self.home.parent / "skills"
        for name in ("sources", "pulled"):
            if (old / name).is_dir() and not (self.home / name).exists():
                self.home.mkdir(parents=True, exist_ok=True)
                with contextlib.suppress(OSError):
                    os.rename(old / name, self.home / name)

    def declare(
        self,
        kind: str,
        *,
        check: Callable[[str], str],
        only: str,
        offered: Callable[[Path], Mapping[str, Path]] | None = None,
        looks_for: str = "",
    ) -> Declared:
        if offered is not None:
            self._offered[kind] = (offered, looks_for or kind)
        return Declared(self, kind, check, only)

    def offers(self, ref: str) -> dict[str, int]:
        """What the copy of `ref` offers, by kind declared with `offered`; empty when it holds no folder to read."""
        root = self._root(ref)
        return {k: len(found(root)) if root is not None else 0 for k, (found, _) in self._offered.items()}

    def _root(self, ref: str) -> Path | None:
        """The folder of a source's copy that the source is limited to; None for a folder of this machine, a copy not made yet, a folder
        the repository no longer holds."""
        if is_folder(ref):
            return None
        return _within(self._copy(ref), parse_source(ref).folder)

    def _copy(self, ref: str) -> Path:
        return self.home / "sources" / slug(parse_source(ref))

    def _unfit(self, source: Source, root: Path) -> DomainError | None:
        """EMPTY_SOURCE when no kind declared finds anything in `root`; None otherwise (or when no kind says what it offers)."""
        if not self._offered or any(len(found(root)) for found, _ in self._offered.values()):
            return None
        looks = ", ".join(f"ni {what}" for _, what in self._offered.values())
        return invalid("EMPTY_SOURCE", f"{source.ref} ne contient {looks} : une bibliothèque vide est refusée")


LOCAL_LIMIT = 65536  # the most `Declared.local` reads of a file


class Declared:
    """What the upstream does for one kind: its lines in the lockfile and its rule for a name."""

    def __init__(self, up: Upstream, kind: str, check: Callable[[str], str], only: str):
        self._up, self._file, self._kind, self._check, self._only = up, up.file, kind, check, only
        self._fetch, self._refresh = up.fetch, up.refresh
        self._home = up.home
        self._pulled = up.home / "pulled"

    # ------------------------------------------------------------------------------------------------------------------ the lockfile

    def director(self, caller: Caller) -> None:
        if not is_director(caller):
            raise refused("DIRECTOR", self._only)

    def writable(self) -> Path:
        if self._file is None:
            raise refused("NO_INSTANCE", "Debussy tourne sans instance : aucun dépôt où écrire les skills")
        return self._file

    def _read(self) -> tuple[list[str], list[Line]]:
        if self._file is None:
            return [], []
        for here in (self._file, self._file.with_name(lockfile.LEGACY)):  # library.toml wins over the old name
            if here.is_file():
                return lockfile.read(here.read_text(), self._kind, self._check, here.name)
        return [], []

    def refs(self) -> list[str]:
        return self._read()[0]

    def lines(self) -> list[Line]:
        return self._read()[1]

    def edit(self, change: Change) -> None:
        """The one write of the lockfile. Under a lock of the runtime (`library.lock`, never in the instance's repository), the file is
        read again, `change` is applied to the sources and lines of this kind it holds now, and the result goes to a temporary file
        renamed over it: two writers, in two processes, lose nothing. What is slow (a clone, a download) is done before, outside; the
        other kinds' lines and the tables no kind names stay as they are."""
        file = self.writable()
        self._home.mkdir(parents=True, exist_ok=True)
        with (self._home / "library.lock").open("w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            before = next((h.read_text() for h in (file, file.with_name(lockfile.LEGACY)) if h.is_file()), "")
            refs, lines = self._read()
            refs, lines = change(refs, lines)
            text = lockfile.write(refs, lines, self._kind, lockfile.others(before, self._kind), lockfile.foreign(before))  # the rest stays
            tmp = file.with_name(file.name + ".tmp")
            tmp.write_text(text)
            os.replace(tmp, file)
            file.with_name(lockfile.LEGACY).unlink(missing_ok=True)  # migrated

    # ------------------------------------------------------------------------------------------------------------------ the sources

    def plug(self, source: Source, caller: Caller, fit: Callable[[Path], DomainError | None] = lambda root: None) -> None:
        """`source` plugged in. Refused to a session, without an instance and for a source plugged already; INVALID for a branch other
        than the repository's default (BRANCH: its copy follows that one alone) and a folder the repository does not hold
        (NO_SUCH_FOLDER), EMPTY_SOURCE for a folder no kind finds anything in, or for what `fit` says of it; NOT_FOUND for a repository that does not answer."""
        self.director(caller)
        self.writable()
        refs = self._read()[0]
        if source.ref in refs:
            raise refused("EXISTS", f"{source.ref} est déjà branchée : « Vérifier » la relit")
        here = self.copy(source.ref)
        shutil.rmtree(here, ignore_errors=True)
        self._fetch(source.where, here)
        problem = self._unfit(source, here, fit)
        if problem is not None:
            shutil.rmtree(here, ignore_errors=True)
            raise problem

        def add(now: list[str], lines: list[Line]) -> tuple[list[str], list[Line]]:
            if source.ref in now:
                raise refused("EXISTS", f"{source.ref} est déjà branchée : « Vérifier » la relit")
            return [*now, source.ref], lines

        self.edit(add)

    def unplug(self, ref: str, caller: Caller, busy: Callable[[list[Line]], list[str]]) -> None:
        """`ref` unplugged: its lines go with it (not the made-own), and its copy. NOT_FOUND (NO_SOURCE) when it is not plugged; REFUSED
        (IN_USE) while `busy`, given the lines that would go, names some."""
        self.director(caller)
        refs, lines = self._read()
        ref = ref.strip()
        self._plugged(ref, refs)
        used = busy([p for p in lines if p.source == ref and not p.own])
        if used:
            raise refused("IN_USE", f"{', '.join(used)} de {ref} sont installés sur des agents : désinstallez-les d'abord")
        if not is_folder(ref):
            shutil.rmtree(self.copy(ref), ignore_errors=True)
        self.edit(lambda now, cur: ([r for r in now if r != ref], [p for p in cur if p.source != ref or p.own]))

    def refresh(self, ref: str, caller: Caller) -> None:
        """The copies read again from their repositories (`ref`, or each source when it is empty); one not made yet is made."""
        self.director(caller)
        refs = self._read()[0]
        if ref.strip():
            self._plugged(ref.strip(), refs)
        for r in [ref.strip()] if ref.strip() else refs:
            if is_folder(r):
                continue
            here = self.copy(r)
            self._refresh(here) if here.is_dir() else self._fetch(parse_source(r).where, here)

    def _plugged(self, ref: str, refs: list[str]) -> None:
        if ref not in refs:
            raise not_found("NO_SOURCE", f"{ref!r} n'est pas branchée ; les bibliothèques : {', '.join(refs) or 'aucune'}")

    def _unfit(self, source: Source, here: Path, fit: Callable[[Path], DomainError | None]) -> DomainError | None:
        if source.branch and git.revision(here, f"origin/{source.branch}") != git.revision(here):
            return invalid(
                "BRANCH",
                f"{source.branch} n'est pas la branche par défaut de {source.where} : une bibliothèque suit celle-là seule ; "
                f"écrivez {source.ref}",
            )
        root = _within(here, source.folder)
        if root is None:
            return invalid("NO_SUCH_FOLDER", f"{source.folder} n'est pas un dossier de {source.where}")
        return self._up._unfit(source, root) or fit(root)

    # ------------------------------------------------------------------------------------------------------------------ the copies

    def copy(self, ref: str) -> Path:
        return self._up._copy(ref)

    def root(self, ref: str) -> Path | None:
        return self._up._root(ref)

    def offers(self, ref: str) -> dict[str, int]:
        return self._up.offers(ref)

    def offered(self, *, first: bool = False, source: str = "") -> list[Offer]:
        """What the plugged sources offer of this kind, in their order; a source with no copy or no folder offers nothing. With `first`, a
        name an earlier source offered is not taken again (within one source, everything stays). With `source`, that source alone."""
        if self._kind not in self._up._offered:
            return []
        found = self._up._offered[self._kind][0]
        refs = self.refs()
        if source:
            self._plugged(source, refs)
            refs = [source]
        out: list[Offer] = []
        seen: set[str] = set()
        for ref in refs:
            if (root := self.root(ref)) is None:
                continue
            copy = self.copy(ref)
            here = [Offer(k.rsplit("/", 1)[-1], ref, f.relative_to(copy).as_posix(), f) for k, f in found(root).items()]
            out.extend(o for o in here if not first or o.name not in seen)
            seen.update(o.name for o in here)
        return out

    def stale(self, name: str, caller: Caller) -> Line:
        """The line of `name` when its source's copy holds another version of its path; only the Director chooses."""
        self.director(caller)
        self.writable()
        line = next((p for p in self.lines() if p.name == name), None)
        if line is None:
            raise not_found(f"NO_{self._kind.upper()}", f"{name} n'est pas tiré d'une bibliothèque")
        if not self.moved(line):
            raise refused("CURRENT", f"{name} : la source ne tient pas d'autre version que celle de l'instance")
        return line

    def keep(self, name: str, caller: Caller) -> None:
        """The line of `name` placed at the version its source holds now, the file untouched: the signal goes out."""
        line = self.stale(name, caller)
        version = self.head(line.source) or line.version
        self.edit(lambda refs, lines: (refs, [replace(p, version=version) if p.name == line.name else p for p in lines]))

    def head(self, ref: str) -> str | None:
        return git.revision(self.copy(ref))

    def commit(self, ref: str) -> str:
        return (self.head(ref) or "")[:SHORT]

    def at(self, line: Line) -> Path | None:
        """The folder of a line at its version in the runtime, downloaded when it is not there; None when it cannot be (no copy of its
        source, its commit gone)."""
        target = self._pulled / f"{line.name}@{line.version[:12]}"
        if target.is_dir():
            return target
        copy = self.copy(line.source)
        try:
            if not copy.is_dir():
                self._fetch(parse_source(line.source).where, copy)
            if not git.fetch(copy, line.version):
                return None
            building = target.with_name(target.name + ".building")
            shutil.rmtree(building, ignore_errors=True)
            git.export(copy, line.version, line.path, building)
        except DomainError:
            return None
        building.rename(target)
        return target

    def local(self, line: Line, file: str) -> bytes | None:
        """A file of a line's folder read where it already is, never downloaded: its kept folder in the runtime, else the source's copy at
        the line's version. None when neither says it (no copy, a commit that copy lacks, no such file, one over 64 KiB)."""
        kept = self._pulled / f"{line.name}@{line.version[:12]}" / file
        try:
            if kept.is_file():
                return kept.read_bytes() if kept.stat().st_size <= LOCAL_LIMIT else None
            copy = self.copy(line.source)
            return git.blob(copy, line.version, f"{line.path}/{file}".lstrip("/"), LOCAL_LIMIT) if copy.is_dir() else None
        except DomainError, OSError:
            return None

    def shown(self, line: Line) -> Path | None:
        kept = self._pulled / f"{line.name}@{line.version[:12]}"
        if kept.is_dir():
            return kept
        here = self.copy(line.source) / line.path
        return here if here.is_dir() else None

    def moved(self, line: Line) -> str:
        """The short id of the version the source's copy holds, when the line's path differs there; empty when it does not, or when the
        copy cannot say (an older commit is fetched to compare, once: the copy keeps it)."""
        copy = self.copy(line.source)
        head = git.revision(copy)
        if head is None or head == line.version:
            return ""
        now = git.revision(copy, f"{head}:{line.path}")
        then = git.revision(copy, f"{line.version}:{line.path}")
        if then is None and git.fetch(copy, line.version):
            then = git.revision(copy, f"{line.version}:{line.path}")
        return head[:SHORT] if now and then and now != then else ""

    def changes(self, line: Line) -> list[str]:
        copy = self.copy(line.source)
        return git.changes(copy, line.version, git.revision(copy) or "", line.path)

    def blob(self, ref: str, path: str, limit: int) -> tuple[str, bytes]:
        version = self.head(ref)
        data = git.blob(self.copy(ref), version, path, limit) if version else None
        if version is None or data is None:
            raise not_found("UPSTREAM", f"{path} ne se lit pas dans la copie de {ref} : « Vérifier » la refait")
        return version, data
