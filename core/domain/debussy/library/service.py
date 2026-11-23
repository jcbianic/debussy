"""library.service: what an instance pulls from a repository, and keeps there (ADR 0077, ADR 0088). It hides Git, the copies kept in the runtime,
the lockfile and the versions; it does not know what an item is: the library hands it the rule a name follows and, when a source is
plugged, the check of what the source holds. Only the Director writes: the rule is held here, once.

    Upstream(file, home, fetch=, refresh=)    over the lockfile (None: no instance) and the runtime folder that keeps the copies (`sources/`)
                                    and the downloads (`pulled/`): one for the instance, shared by every kind
    .declare(kind, check=, only=)   the upstream of one kind: the `kind` of the lines it writes, the rule `check` gives a name and what
                                    is said (`only`) to whoever is not the Director; it has the verbs below
    .director(caller)               REFUSED (DIRECTOR) unless the Director
    .writable()                     REFUSED (NO_INSTANCE) when there is no lockfile to write; its path otherwise
    .refs(); .lines(); .save(refs, lines)    the sources plugged, in order, and the lines pulled; the lockfile written again
    .plug(source, caller, fit)      a source plugged: copied, held to its default branch and to its folder, then `fit(root)` (None, or why
                                    the source is no use); written only then
    .unplug(ref, caller, busy)      a source unplugged, its copy and its lines with it (the made-own stay), but not while `busy` names lines
    .refresh(ref, caller)           the copies read again (one, or each when `ref` is empty)
    .copy(ref); .root(ref); .head(ref); .commit(ref)    where a source's copy is, the folder of it the source is limited to (None when
                                    there is none), the version it holds and that version as shown
    .at(line)                       the folder of a line at its version, downloaded when it is not there yet; None when it cannot be
    .shown(line)                    that folder when it is there, else the line's path in the source's copy, to show
    .moved(line)                    the version the source holds when the line's path differs there, as shown; empty otherwise
    .changes(line)                  the files that differ between the line's version and the source's
    .blob(ref, path, limit)         a file of a source's copy at the version it holds, as (version, bytes); INVALID (TOO_BIG) over `limit`;
                                    NOT_FOUND (UPSTREAM) when the copy cannot say"""

from __future__ import annotations

import shutil
from collections.abc import Callable
from pathlib import Path

from debussy import git
from debussy.kernel.caller import Caller
from debussy.kernel.errors import DomainError, invalid, not_found, refused
from debussy.library import model as lockfile
from debussy.library.model import Line, Source, is_folder, parse_source, slug

SHORT = 7  # a version as shown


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
        self.fetch, self.refresh = fetch or git.clone, refresh or git.update

    def declare(self, kind: str, *, check: Callable[[str], str], only: str) -> Declared:
        return Declared(self, kind, check, only)


class Declared:
    """What the upstream does for one kind: its lines in the lockfile and its rule for a name."""

    def __init__(self, up: Upstream, kind: str, check: Callable[[str], str], only: str):
        self._file, self._kind, self._check, self._only = up.file, kind, check, only
        self._fetch, self._refresh = up.fetch, up.refresh
        self._kept, self._pulled = up.home / "sources", up.home / "pulled"

    # ------------------------------------------------------------------------------------------------------------------ the lockfile

    def director(self, caller: Caller) -> None:
        if caller.kind != "director":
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

    def save(self, refs: list[str], lines: list[Line]) -> None:
        file = self.writable()
        before = next((h.read_text() for h in (file, file.with_name(lockfile.LEGACY)) if h.is_file()), "")
        file.write_text(lockfile.write(refs, lines, self._kind, lockfile.others(before, self._kind)))  # the other kinds' lines stay
        file.with_name(lockfile.LEGACY).unlink(missing_ok=True)  # migrated

    # ------------------------------------------------------------------------------------------------------------------ the sources

    def plug(self, source: Source, caller: Caller, fit: Callable[[Path], DomainError | None]) -> None:
        """`source` plugged in. Refused to a session, without an instance and for a source plugged already; INVALID for a branch other
        than the repository's default (BRANCH: its copy follows that one alone) and a folder the repository does not hold
        (NO_SUCH_FOLDER), or for what `fit` says of the folder; NOT_FOUND for a repository that does not answer."""
        self.director(caller)
        self.writable()
        refs, lines = self._read()
        if source.ref in refs:
            raise refused("EXISTS", f"{source.ref} est déjà branchée : « Vérifier » la relit")
        here = self.copy(source.ref)
        shutil.rmtree(here, ignore_errors=True)
        self._fetch(source.where, here)
        problem = self._unfit(source, here, fit)
        if problem is not None:
            shutil.rmtree(here, ignore_errors=True)
            raise problem
        self.save([*refs, source.ref], lines)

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
        self.save([r for r in refs if r != ref], [p for p in lines if p.source != ref or p.own])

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
        root = here / source.folder
        if not root.is_dir():
            return invalid("NO_SUCH_FOLDER", f"{source.folder} n'est pas un dossier de {source.where}")
        return fit(root)

    # ------------------------------------------------------------------------------------------------------------------ the copies

    def copy(self, ref: str) -> Path:
        return self._kept / slug(parse_source(ref))

    def root(self, ref: str) -> Path | None:
        """The folder of a source's copy that the source is limited to; None for a folder of this machine, a copy not made yet, a folder
        the repository no longer holds."""
        if is_folder(ref):
            return None
        root = self.copy(ref) / parse_source(ref).folder
        return root if root.is_dir() else None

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
