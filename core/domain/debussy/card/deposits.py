"""deposits: `Deposits`, what a card's deposits are read back as (card 515, the audit's first debt), what `Cards.deposits` is: the file of
an artifact, its text line by line and against the version before, a version of a type as it was deposited, the handoff a green decision
closed. The rows and the journal's seals are read under the ledger's lock, the files with it released; the files are the module
Artefact's, kept in its media.

    artifact(key, n)                 where the file of the artifact at line `n` of the card's journal is kept, and its name
    source(key, n)                   its text, line by line, and its revision against the same file of the version just before
    deposited(key, type, version)    a version of a type as it was deposited (0: the last): each file's text, a link's addresses
    handoffs(ids)                    of each card whose type declares a handoff: the last version a green decision closed"""

from __future__ import annotations

from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any

from debussy.artifact import FORMS, Artifact, ArtifactFile, Artifacts, ArtifactSource, revised, versions
from debussy.card import journal as j
from debussy.card import proposals as pr
from debussy.card.journal import Words
from debussy.card.model import CardEntry
from debussy.card.reading import Reading
from debussy.card.views import Deposited, DepositedFile, Handoff
from debussy.kernel.errors import invalid, not_found

REVISION_LINES_MAX = 5_000  # a text longer than this, either version, is served without its revision: a line diff is quadratic at worst


class Deposits:
    def __init__(
        self,
        reading: Reading,
        lock: Any,
        artifacts: Artifacts,
        *,
        need: Callable[[str], CardEntry],
        card: Callable[[int], CardEntry | None],
        words: Callable[[CardEntry], Words],
    ):
        """What `Cards` hands it, all three read under the lock: `need`, the card of a key (not found: `UNKNOWN`); `card`, the card of a
        number, None when it is gone; `words`, what the card's board and type declare now (none on no board, or one that no longer reads)."""
        self._reading, self._lock, self._artifacts = reading, lock, artifacts
        self._need, self._card, self._words = need, card, words

    def artifact(self, key: str, n: str) -> ArtifactFile:
        """Where the file of the artifact at line `n` of the card's journal is kept, and the name it was deposited with."""
        with self._lock:
            c = self._need(key)
            a = self._reading.held(c.id).get(int(n)) if n.isdigit() else None
        if a is None:
            raise not_found("ARTIFACT", f"carte {c.id} : pas d'artefact {n!r}")
        if a.pruned:
            raise not_found("ARTIFACT", f"carte {c.id} : le fichier de l'artefact {n} a été retiré par l'élagage")
        if not a.deposit.file:
            raise not_found("ARTIFACT", f"carte {c.id} : l'artefact {n} est un lien, pas un fichier")
        path = self._artifacts.path(f"card:{c.id}", a)
        if not path.is_file():
            raise not_found("ARTIFACT", f"carte {c.id} : le fichier de l'artefact {n} n'est plus là ({path})")
        return ArtifactFile(path=str(path), name=a.name, form=self._reading.form(c, a.deposit.type))

    def source(self, key: str, n: str) -> ArtifactSource:
        """The text of the file of the artifact at line `n` of the card's journal, line by line (what a comment's `line` counts), read
        with the lock released. Only a file of the form `file` has one, and only a text. With it, `revision`: that text compared with the
        same file of the version just before (`previous`), None when there is none, or it is pruned or no text."""
        lines, card, back = self._source(key, int(n) if n.isdigit() else -1)
        before = self._lines_before(card, back)
        if before and max(len(before[1]), len(lines)) > REVISION_LINES_MAX:
            before = None
        return ArtifactSource(lines=lines, revision=None if before is None else revised(before[1], lines, before[0]))

    def _source(self, key: str, n: int) -> tuple[list[str], int, tuple[int, Artifact] | None]:
        """The lines of artifact `n`, its card, and the artifact of the version just before it with that version's number (`previous`).
        The journal's seals are read under the lock, as `deposited` does, the file with it released."""
        with self._lock:
            c = self._need(key)
            journal, held = self._reading.journal(c.id)
            a = held.get(n)
            words = self._words(c)
            back = None if a is None else pr.previous(a, held.values(), j.seals(journal, words))
        if a is None:
            raise not_found("ARTIFACT", f"carte {c.id} : pas d'artefact {n}")
        dep = a.deposit
        if dep.url or dep.shot or not FORMS[self._reading.form(c, dep.type)].text:
            raise invalid("COMMENT_FORM", f"carte {c.id} : l'artefact {n} n'est pas un fichier de texte, il n'a pas de ligne à commenter")
        f = self.artifact(key, str(n))  # a pruned file, a file gone: not found
        try:
            lines = j.source_lines(Path(f.path).read_text(encoding="utf-8"))
        except UnicodeDecodeError:
            raise invalid("COMMENT_FORM", f"carte {c.id} : l'artefact {n} n'est pas du texte") from None
        return lines, c.id, back

    def _lines_before(self, card: int, back: tuple[int, Artifact] | None) -> tuple[int, list[str]] | None:
        """The lines of the artifact `back` (a version and its file), None when it is no more there or not a text."""
        if back is None or back[1].pruned or not back[1].deposit.file:
            return None
        path = self._artifacts.path(f"card:{card}", back[1])
        try:
            return back[0], j.source_lines(path.read_text(encoding="utf-8"))
        except OSError, UnicodeDecodeError:
            return None

    def deposited(self, key: str, type: str, version: int = 0) -> Deposited:
        """The version `version` of the type `type` as it was deposited (0: the last): the text of each of its files (a capture: where it is kept). A link has
        no last version: each of its addresses is one, and all of them are given, a line each (`versions`). The rows are read under the lock, the files with it released. Nothing deposited, or a file gone (pruned, removed
        by hand), is not found."""
        with self._lock:
            c = self._need(key)
            journal, held = self._reading.journal(c.id)
            words = self._words(c)
        if version < 0:
            raise invalid("VERSION", f"la version se compte à partir de 1 (0 : la dernière), pas {version}")
        found = versions([a for a in held.values() if a.deposit.type == type], j.seals(journal, words)).get(type, [])
        if not found:
            raise not_found("ARTIFACT", f"carte {c.id} : rien n'est déposé sous le type {type!r}")
        if version and version > len(found):
            raise not_found("ARTIFACT", f"carte {c.id} : pas de version {version} sous le type {type!r} ({len(found)} en tout)")
        form = self._reading.form(c, type)
        files = []
        for a in (
            [v.artifacts[-1] for v in found]
            if FORMS[form].deposit == "address" and not version
            else found[(version or len(found)) - 1].artifacts
        ):
            if not a.deposit.file:
                files.append(DepositedFile(name=a.name, url=a.deposit.url))
                continue
            path = self._artifacts.path(f"card:{c.id}", a)
            if a.pruned or not path.is_file():
                raise not_found("ARTIFACT", f"carte {c.id} : le fichier {a.name} n'est plus là (élagué ou retiré)")
            if FORMS[form].shots:
                files.append(DepositedFile(name=a.name, path=str(path)))
                continue
            try:
                files.append(DepositedFile(name=a.name, text=path.read_text(encoding="utf-8")))
            except UnicodeDecodeError:
                files.append(DepositedFile(name=a.name, path=str(path)))  # not text: where it is kept
            except OSError as e:
                raise not_found("ARTIFACT", f"carte {c.id} : le fichier {a.name} ne se lit pas ({e.strerror})") from None
        return Deposited(card=c.id, type=type, label=words.artifacts.get(type, type), form=form, version=version or len(found), files=files)

    def handoffs(self, ids: Iterable[int]) -> list[Handoff]:
        """The handoff of each of these cards whose type declares one: its type, its label, and `version`, the number of the last version a
        green decision closed (0: none yet; a version still waiting for its verdict does not count). A card that is gone, or whose type
        declares none, is left out. Read from the ledger alone, in one pass under the lock."""
        out: list[Handoff] = []
        with self._lock:
            for n in ids:
                c = self._card(n)
                if c is None:
                    continue
                words = self._words(c)
                kind = next((t for t in words.types if t.handoff), None)
                if kind is None:
                    continue
                journal, held = self._reading.journal(c.id)
                by = {e.id: e for e in journal}
                found = versions([a for a in held.values() if a.deposit.type == kind.id], j.seals(journal, words)).get(kind.id, [])
                green = [i for i, v in enumerate(found, 1) if v.closed and j.chosen(by[v.closed]).green]
                out.append(Handoff(card=c.id, type=kind.id, label=kind.label, version=green[-1] if green else 0))
        return out
