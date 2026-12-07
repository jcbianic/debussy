"""documents: the documents an agent keeps (`owns`, ADR 0068), read and edited from its page. A document is a Markdown file under a path
the owner keeps; the file stays the truth (`repo:` the Product's clone, `instance:` the instance's repository), this reads and writes it.
The Director's edit is written straight in the file and traced in the runtime (`<runtime>/documents/<owner>.jsonl`), so that the keeper
is told of it at its next session (`edits`). The owner is an opaque key: the module knows no agent.

    Documents(instance, runtime, kept, repo)  over the instance's folder, the runtime, what an owner keeps (`kept`: a callable by key)
                                      and where the Product's clone is (`repo`: a callable, None while there is none)
    .listing(id)                      the paths the owner keeps and the Markdown files under them (`DocumentList`)
    .read(id, path)                  one of them, with its last edits (`DocumentRead`); NOT_FOUND when it is not one of the owner's
    .write(id, path, text, caller)    its text replaced, the Director's act, traced; INVALID when the text is too big
    .question(id, path)               what opens a question about the document: its text as it is now (NOT_FOUND when it is not the owner's)
    edits(runtime, id, at)            the edits made after `at` (a stamp), oldest first: what its keeper is told at its next session"""

from __future__ import annotations

import json
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from debussy.documents.kept import Kept
from debussy.kernel.caller import Caller, is_director
from debussy.kernel.clock import now, stamp
from debussy.kernel.draft import Draft, Gestures
from debussy.kernel.errors import invalid, not_found, refused
from debussy.kernel.views import View

KIND = ".md"  # what a document is, for now: others (a diagram, a page) will come by the suffix of their file
LIMIT = 512 * 1024  # bytes: the most a document read or written may hold
FOLDER = "documents"  # in the runtime
MAX_FILES = 500  # the most documents listed under one path


class OwnedPath(View):
    """A path the agent keeps, as its file says it, and whether it is there."""

    path: str  # `repo:docs/architecture`
    mode: str  # shared | strict
    present: bool
    where: str = ""  # why it is not readable now (no clone of the Product, no such folder); empty when it is


class DocumentEntry(View):
    """A Markdown file under a path the agent keeps."""

    path: str  # `repo:docs/architecture/overview.md`
    name: str  # its file's name
    mode: str
    size: int
    modified: str  # a UTC stamp


class DocumentEdit(View):
    at: str
    by: str
    size: int


class DocumentList(View):
    agent: str
    owns: list[OwnedPath]
    documents: list[DocumentEntry]


class DocumentRead(View):
    agent: str
    path: str
    name: str
    mode: str
    text: str
    modified: str
    edits: list[DocumentEdit]  # the Director's last edits, newest first


@dataclass(frozen=True)
class _Found:
    owned: Kept
    file: Path


class Documents:
    def __init__(
        self,
        instance: Path | None,
        runtime: Path,
        kept: Callable[[str], Sequence[Kept]],
        repo: Callable[[], Path | None] = lambda: None,
        clock: Callable[[], str] | None = None,
        draft: Draft | None = None,
    ):
        self._instance, self._runtime, self._owns, self._repo = instance.resolve() if instance is not None else None, runtime, kept, repo
        self._w = Gestures(draft, self._instance)  # a document of the instance's scope is its definition (ADR 0063, D3)
        self._clock = clock or now

    # ------------------------------------------------------------------------------------------------------------------- reads

    def listing(self, id: str) -> DocumentList:
        paths, documents = [], []
        for k in self._owns(id):
            root, why = self._where(k)
            present = root is not None and root.exists()
            paths.append(OwnedPath(path=k.path, mode=k.mode, present=present, where="" if present else why or "il n'y a rien à ce chemin"))
            if root is not None and present:
                for f in self._files(root):
                    base = self._base(k)
                    assert base is not None
                    documents.append(self._entry(k, base, f))
        documents.sort(key=lambda e: e.path)
        return DocumentList(agent=id, owns=paths, documents=documents)

    def read(self, id: str, path: str) -> DocumentRead:
        found = self._find(id, path)
        if not found.file.is_file():
            raise not_found("DOCUMENT", f"{path} : le fichier n'existe pas (encore)")
        if found.file.stat().st_size > LIMIT:
            raise invalid("DOCUMENT", f"{path} : plus de {LIMIT // 1024} Ko, trop gros pour la page")
        try:
            text = found.file.read_text()
        except UnicodeDecodeError:
            raise invalid("DOCUMENT", f"{path} : ce n'est pas du texte") from None
        return DocumentRead(
            agent=id,
            path=path,
            name=found.file.name,
            mode=found.owned.mode,
            text=text,
            modified=_stamp(found.file),
            edits=[DocumentEdit(**e) for e in reversed(self._edits(id, path))][:10],
        )

    def question(self, id: str, path: str) -> str:
        """What opens a question about the document `path` an owner keeps: its text, as it is now (ADR 0068)."""
        return f"Question sur le document `{path}`, dont voici le texte à l'instant :\n\n````md\n{self.read(id, path).text}\n````"

    # ------------------------------------------------------------------------------------------------------------------ writes

    def write(self, id: str, path: str, text: str, caller: Caller) -> DocumentRead:
        if not is_director(caller):
            raise refused(
                "DIRECTOR",
                "seul le Directeur édite un document depuis la page de l'agent ; les autres agents passent par le gardien (ADR 0068)",
            )
        if len(text.encode()) > LIMIT:
            raise invalid("DOCUMENT", f"plus de {LIMIT // 1024} Ko : un document de la page tient dans cette taille")
        found = self._find(id, path)
        file = self._w.at(found.file) if self._instance is not None and found.file.is_relative_to(self._instance) else found.file
        with self._w.gesture(f"document edit {id}", caller) as touched:
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text(text)
            if file != found.file:
                touched(str(found.file.relative_to(self._instance)))  # type: ignore[union-attr]
        folder = self._runtime / FOLDER
        folder.mkdir(parents=True, exist_ok=True)
        entry = {"at": self._clock(), "path": path, "by": "director", "size": len(text.encode())}
        with (folder / f"{id}.jsonl").open("a") as log:
            log.write(json.dumps(entry, ensure_ascii=False) + "\n")
        return self.read(id, path)

    # ------------------------------------------------------------------------------------------------------------------ internals

    def _base(self, k: Kept) -> Path | None:
        """The folder `k`'s scope is rooted at: the instance's repository, or the Product's clone."""
        if k.scope == "instance":
            return self._instance
        root = self._repo()
        return root.resolve() if root is not None else None

    def _where(self, k: Kept) -> tuple[Path | None, str]:
        base = self._base(k)
        if base is None:
            return None, "le dépôt du Product n'a pas de clone sur cette machine" if k.scope == "repo" else "pas d'instance"
        target = (base / "/".join(k.parts)).resolve()
        if not target.is_relative_to(base):
            return None, "le chemin sort du dépôt"
        return target, ""

    def _files(self, root: Path) -> list[Path]:
        if root.is_file():
            return [root] if root.suffix == KIND else []
        found = sorted(
            p for p in root.rglob(f"*{KIND}") if p.is_file() and not any(part.startswith(".") for part in p.relative_to(root).parts)
        )
        return found[:MAX_FILES]

    def _entry(self, k: Kept, base: Path, f: Path) -> DocumentEntry:
        rel = f.resolve().relative_to(base).as_posix()
        return DocumentEntry(path=f"{k.scope}:{rel}", name=f.name, mode=k.mode, size=f.stat().st_size, modified=_stamp(f))

    def _find(self, id: str, path: str) -> _Found:
        """The file `path` names, when it is a Markdown file under a path the agent keeps."""
        scope, sep, rest = path.partition(":")
        parts = [x for x in rest.split("/") if x]
        if not sep or ".." in parts or not parts or not path.endswith(KIND):
            raise invalid("DOCUMENT", f"{path} : « repo:<chemin>.md » ou « instance:<chemin>.md » est attendu (du Markdown, sans « .. »)")
        asked = Kept(f"{scope}:{'/'.join(parts)}")
        for k in self._owns(id):
            if k.scope == scope and asked.parts[: len(k.parts)] == k.parts:
                root, why = self._where(k)
                base = self._base(k)
                if root is None or base is None:
                    raise not_found("DOCUMENT", f"{path} : {why}")
                file = (base / "/".join(parts)).resolve()
                if not file.is_relative_to(base):
                    raise invalid("DOCUMENT", f"{path} : le chemin sort du dépôt")
                return _Found(k, file)
        raise not_found("DOCUMENT", f"{path} : l'agent {id!r} ne garde pas ce chemin (owns)")

    def _edits(self, id: str, path: str) -> list[dict[str, Any]]:
        return [e for e in _log(self._runtime, id) if e.get("path") == path]


def _log(runtime: Path, id: str) -> list[dict[str, Any]]:
    file = runtime / FOLDER / f"{id}.jsonl"
    if not file.is_file():
        return []
    found = []
    for line in file.read_text().splitlines():
        try:
            found.append(json.loads(line))
        except json.JSONDecodeError:
            continue
    return found


def edits(runtime: Path, id: str, at: str) -> list[tuple[str, str]]:
    """The edits the Director made to what `id` keeps after the stamp `at`: (path, stamp), oldest first. Read from the trace alone."""
    return [(e["path"], e["at"]) for e in _log(runtime, id) if e["at"] > at]


def _stamp(f: Path) -> str:
    return stamp(f.stat().st_mtime)
