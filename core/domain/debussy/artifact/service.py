"""service: `Artifacts`, the module Artefact's table and media, read and written for an owner it knows only as an opaque `<kind>:<ref>`
(ADR 0060). A deposit is made in two steps around its owner's transaction (D8): `prepare` checks what is deposited by its type's form
and copies its files into the media, the lock released; then, in the transaction the owner holds open, the owner writes its line and
`add` writes the row at that line's place (`add` never opens one itself: `Ledger.transaction` does not nest); a failure drops the files
copied. Pruning is the same shape: `prune` marks the rows in the owner's transaction, `drop` removes their files after it."""

from __future__ import annotations

from collections.abc import Iterable, Iterator, Sequence
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path
from typing import NamedTuple
from uuid import uuid4

from debussy.artifact.model import (
    FORMS,
    PROTOTYPE_MAX,
    Artifact,
    ArtifactType,
    Criterion,
    Deposit,
    Finding,
    Node,
    Proposal,
    Question,
    Shot,
    Step,
    Ticket,
    checked_url,
    commit_read,
    configured,
    criteria,
    dag,
    diagram,
    findings,
    is_image,
    is_video,
    manifest,
    named_files,
    proposals,
    prototype,
    questionnaire,
    served,
    tickets,
    video,
    video_named,
    walkthrough,
)
from debussy.artifact.store import ArtifactStore
from debussy.kernel.caller import Caller, pair
from debussy.kernel.errors import invalid, not_found
from debussy.kernel.media import Media, read_text
from debussy.kernel.sqlite import Ledger
from debussy.kernel.text import checked_title


class Artifacts:
    def __init__(self, ledger: Ledger, *, media: Path):
        """`media`: where its owners' files are kept, a folder per owner, named by its ref (the owner chooses the root: a kind each)."""
        self._ledger, self._store, self._lock = ledger, ArtifactStore(ledger), ledger.lock
        self._media = Media(media)

    @contextmanager
    def prepare(
        self,
        owner: str,
        type: ArtifactType,
        files: Sequence[Path] = (),
        *,
        url: str = "",
        title: str = "",
        interactive: bool = False,
        commit: str = "",
        path: str = "",
        folder: Path | None = None,
    ) -> Iterator[list[tuple[str, Deposit]]]:
        """Step (1) of a deposit on `owner` (ADR 0060, D8), to be entered with the lock released: `files`, or the link `url` (its line
        named `title`, by default the address), checked as the form of `type` says, and each file copied into the owner's media. It
        yields what to write, each deposit with the name it is deposited with, one token for them all: the owner writes its lines and
        `add`s their rows in its transaction, inside the block. Anything raised in the block drops the files copied. Captures are tied to
        the commit their manifest declares (never read: ADR 0018). A server (ADR 0097) is deposited with no file and no address, only a
        `commit` and an optional `path`; captures take a `commit` too, the one their depositor read (ADR 0099), no other form takes either.
        `folder`, instead of `files`: what the form takes of a folder a recipe wrote (captures: its one manifest and the images it names;
        a file: each file at its top; the rest is left aside), a form that cannot take one refuses it."""
        ref = _ref(owner)
        if folder is not None:
            if files:
                raise invalid("ARTIFACT", f"« {type.label} » : un dossier ou des fichiers, pas les deux")
            files = _from_folder(type, folder)
        token = uuid4().hex[:8]
        if type.form == "server":
            if files or url.strip() or title.strip():
                raise invalid("ARTIFACT", f"« {type.label} » est un serveur : un commit (et un chemin), ni fichier ni adresse")
            sha, page = served(commit, path)
            yield [(checked_title(title) or type.label, Deposit(type.id, "", set=token, interactive=interactive, commit=sha, path=page))]
            return
        if path or (commit and not FORMS[type.form].shots):
            raise invalid(
                "ARTIFACT",
                f"« {type.label} » ne se dépose pas avec un commit ou un chemin : cela ne vaut que pour un serveur ou une visite",
            )
        if type.form == "link":
            if files:
                raise invalid("ARTIFACT", f"« {type.label} » est un lien : une adresse, pas de fichier")
            address = checked_url(url)
            yield [(checked_title(title) or address, Deposit(type.id, "", url=address, set=token, interactive=interactive))]
            return
        if url.strip() or title.strip():
            raise invalid("ARTIFACT", f"« {type.label} » se dépose comme un fichier, pas comme une adresse")
        if not files:
            raise invalid("FILE", "aucun fichier à déposer")
        found, sha = _checked(type, files, commit)
        kept: list[str] = []
        try:
            for r in found:
                kept.append(self._media.keep(ref, r.file, under=type.id))
            yield [
                (
                    r.file.name,
                    Deposit(
                        type.id,
                        n,
                        r.questions,
                        token,
                        shot=r.shot,
                        interactive=interactive,
                        commit=sha,
                        nodes=r.nodes,
                        dropped=r.dropped,
                        proposals=r.proposals,
                        criteria=r.criteria,
                        findings=r.findings,
                        preamble=r.preamble,
                        steps=r.steps,
                        tickets=r.tickets,
                    ),
                )
                for r, n in zip(found, kept, strict=True)
            ]
        except BaseException:
            for n in kept:
                self._media.drop(ref, n)
            raise

    def add(self, owner: str, place: int, at: str, actor: Caller, name: str, deposit: Deposit) -> Artifact:
        """The row of a deposit, at `place`, the place of its line in `owner`'s journal, written in the transaction the owner holds
        open: written alone, it would say a deposit its owner's journal does not."""
        _ref(owner)
        found = Artifact(place, at, actor, name, deposit)
        with self._lock:
            if not self._ledger.db.in_transaction:
                raise RuntimeError("an artifact's row is written in its owner's transaction, with its line")
            self._store.add(owner, found)
        return found

    def of(self, owner: str) -> dict[int, Artifact]:
        """What `owner` holds, by place."""
        with self._lock:
            return self._store.of(owner)

    def of_each(self, owners: Iterable[str]) -> dict[str, dict[int, Artifact]]:
        """What each of `owners` holds, by place, read at once (a page of many owners)."""
        with self._lock:
            return self._store.of_each(owners)

    def path(self, owner: str, a: Artifact) -> Path:
        """Where the file of `a`, which `owner` holds, is kept (it may be gone: pruned, or removed by hand)."""
        return self._media.path(_ref(owner), a.deposit.file)

    def prune(self, owner: str, places: Sequence[int], at: int) -> None:
        """The artifacts at `places` marked as their files gone, by the line at place `at` of `owner`'s journal that says it, written
        in the same transaction the owner holds open; `drop` removes the files once it is over."""
        with self._lock:
            if not self._ledger.db.in_transaction:
                raise RuntimeError("an artifact's row is written in its owner's transaction, with its line")
            self._store.prune(owner, places, at)

    def purge(self, owners: Iterable[str]) -> int:
        """Every row of these owners removed, in the transaction their deletion holds open (how many): an owner that is itself gone keeps
        no deposit. Its files are the owner's to clear from its media, after."""
        with self._lock:
            if not self._ledger.db.in_transaction:
                raise RuntimeError("an artifact's row is removed in its owner's transaction, with its line")
            return self._store.purge(owners)

    def linked(self, type: str, addresses: str) -> list[tuple[str, str]]:
        """The owners (`<kind>:<ref>`) that deposited a link of `type` whose address contains `addresses`, each with that address."""
        with self._lock:
            return self._store.linked(type, addresses)

    def drop(self, owner: str, places: Sequence[int]) -> None:
        """The files of the artifacts at `places` that `owner` holds removed from its media (a link has none), the lock released: once
        the transaction that pruned them is over."""
        held = self.of(owner)
        for n in places:
            if file := held[n].deposit.file:
                self._media.drop(_ref(owner), file)


def _ref(owner: str) -> str:
    """The ref of an owner (`<kind>:<ref>`), which names its folder of the media."""
    return pair(owner)[1]


def _from_folder(t: ArtifactType, folder: Path) -> list[Path]:
    """The files of a deposit that a form takes of `folder`, written by a recipe: for captures its one top-level manifest and the images
    it names, for a file each top-level file; everything else is left aside, never refused (an e2e writes more than it declares)."""
    if FORMS[t.form].recipe != "produces":
        raise invalid("ARTIFACT", f"« {t.label} » ne prend pas un dossier : cela ne vaut que pour des captures ou un fichier")
    if not folder.is_dir():
        raise not_found("FILE", f"pas de dossier {folder}")
    top = sorted(f for f in folder.iterdir() if f.is_file())
    if t.form == "file":
        return top
    toml = [f for f in top if f.suffix == ".toml"]
    if len(toml) != 1:
        raise invalid("MANIFEST", f"{t.label} : le dossier a un seul fichier TOML de premier niveau, le manifeste ([[shots]])")
    named = set(named_files(read_text(toml[0])))
    return [toml[0], *(f for f in top if f.name in named)]


class _Read(NamedTuple):
    """A file of a deposit and what its form reads from it: a questionnaire's questions, a capture's shot, a dag's boxes and the boxes
    it drops, a markdown file's proposals."""

    file: Path
    questions: tuple[Question, ...] = ()
    shot: Shot | None = None
    nodes: tuple[Node, ...] = ()
    dropped: tuple[str, ...] = ()
    proposals: tuple[Proposal, ...] = ()
    findings: tuple[Finding, ...] = ()
    criteria: tuple[Criterion, ...] = ()
    tickets: tuple[Ticket, ...] = ()
    preamble: str = ""
    steps: tuple[Step, ...] = ()


def _proposals(f: Path) -> tuple[Proposal, ...]:
    """The proposals of a markdown file; a file that is not one, or not text, has none."""
    if f.suffix.lower() != ".md":
        return ()
    if not f.is_file():
        raise not_found("FILE", f"pas de fichier {f}")
    try:
        return proposals(f.read_text(encoding="utf-8"))
    except UnicodeDecodeError:
        return ()
    except OSError as e:
        raise invalid("FILE", f"{f} : {e.strerror}") from None


def _findings(f: Path) -> tuple[Finding, ...]:
    """The findings of the markdown file that carries a review; a file that is not one, or not text, has none."""
    if f.suffix.lower() != ".md":
        return ()
    try:
        return findings(f.read_text(encoding="utf-8"))
    except UnicodeDecodeError:
        return ()
    except FileNotFoundError:
        raise not_found("FILE", f"pas de fichier {f}") from None
    except OSError as e:
        raise invalid("FILE", f"{f} : {e.strerror}") from None


def _walkthrough(f: Path) -> tuple[str, tuple[Step, ...]]:
    """The preamble and the steps of the markdown file that carries a walkthrough; a file that is not text is refused."""
    try:
        return walkthrough(f.read_text(encoding="utf-8"))
    except UnicodeDecodeError:
        raise invalid("WALKTHROUGH", f"{f.name} n'est pas un texte : la visite s'écrit en Markdown") from None
    except FileNotFoundError:
        raise not_found("FILE", f"pas de fichier {f}") from None
    except OSError as e:
        raise invalid("FILE", f"{f} : {e.strerror}") from None


def _criteria(f: Path, section: str) -> tuple[Criterion, ...]:
    """The criteria of the markdown file that carries a contract, in its `section`; a file that is not text is refused."""
    try:
        return criteria(f.read_text(encoding="utf-8"), section)
    except UnicodeDecodeError:
        raise invalid("CONTRACT", f"{f.name} n'est pas un texte : le contrat s'y écrit en Markdown") from None
    except FileNotFoundError:
        raise not_found("FILE", f"pas de fichier {f}") from None
    except OSError as e:
        raise invalid("FILE", f"{f} : {e.strerror}") from None


def _tickets(f: Path) -> tuple[Ticket, ...]:
    """The tickets of the markdown file that carries a plan; a file that is not text is refused."""
    try:
        return tickets(f.read_text(encoding="utf-8"))
    except UnicodeDecodeError:
        raise invalid("CONTRACT", f"{f.name} n'est pas un texte : le plan s'écrit en Markdown") from None
    except FileNotFoundError:
        raise not_found("FILE", f"pas de fichier {f}") from None
    except OSError as e:
        raise invalid("FILE", f"{f} : {e.strerror}") from None


def _checked(t: ArtifactType, files: Sequence[Path], commit: str = "") -> tuple[list[_Read], str]:
    """The files of a deposit checked by the form of `t`, each with what its form reads from it (`_Read`), and the commit captures
    declare; a mistake is refused. Captures drop their manifest: it is not kept."""
    for f in files:
        diagram(f.name, _size(f))
        video(f.name, _size(f))
    if t.form == "captures":
        shots, sha = _captures(t, files, commit)
        return [_Read(f, shot=s) for f, s in shots.items()], sha  # in the manifest's order: the flow's, not the command line's
    if t.form == "dag":
        if len(files) != 1:
            raise invalid("DAG", f"{t.label} : un DAG est un seul fichier TOML, toujours entier")
        nodes, dropped = dag(read_text(files[0]))
        return [_Read(files[0], nodes=nodes, dropped=dropped)], ""
    if t.form == "prototype":
        if len(files) != 1:
            raise invalid("PROTOTYPE", f"{t.label} : un prototype est un seul fichier .html")
        prototype(files[0].name, _head(files[0], PROTOTYPE_MAX + 1))
    if t.form == "questionnaire":
        return [_Read(f, questionnaire(read_text(f))) for f in files], ""
    if t.form == "file" and t.contract:
        if len(files) != 1 or files[0].suffix.lower() != ".md":
            raise invalid("CONTRACT", f"{t.label} : un dépôt qui porte le contrat est un seul fichier .md")
        return [_Read(files[0], proposals=_proposals(files[0]), criteria=_criteria(files[0], t.contract))], ""
    if t.form == "file" and t.plan:
        if len(files) != 1 or files[0].suffix.lower() != ".md":
            raise invalid("CONTRACT", f"{t.label} : un dépôt qui porte le plan est un seul fichier .md")
        return [_Read(files[0], proposals=_proposals(files[0]), tickets=_tickets(files[0]))], ""
    if t.form == "file" and t.walkthrough:
        if len(files) != 1 or files[0].suffix.lower() != ".md":
            raise invalid("WALKTHROUGH", f"{t.label} : une visite est un seul fichier .md")
        preamble, steps = _walkthrough(files[0])
        return [_Read(files[0], preamble=preamble, steps=steps)], ""
    reads = [
        _Read(f, proposals=_proposals(f) if t.form == "file" else (), findings=_findings(f) if t.form == "file" and t.findings else ())
        for f in files
    ]
    seen: dict[str, Path] = {}
    for r in reads:  # one deposit is one review: an `Rn` stands once in all its files
        for x in r.findings:
            if x.id in seen:
                raise invalid(
                    "FINDING", f"{x.id} est posé deux fois, dans {seen[x.id].name} et dans {r.file.name} : un constat ne se réemploie pas"
                )
            seen[x.id] = r.file
    return reads, ""


def _captures(t: ArtifactType, files: Sequence[Path], given: str = "") -> tuple[dict[Path, Shot], str]:
    """A deposit of captures is its manifest (one TOML, `[[shots]]`) and the images it describes, each checked to be an image, and the
    commit they were taken at: declared, or read by Debussy (`given`, which a manifest that says its own must match, the one a prefix of
    the other, else refused `COMMIT`; none at all, each deposit is its own version). A
    capture with no `ref` is told its own: `origin/HEAD` for a before, the short commit for an
    after."""
    names = [f.name for f in files]
    if len(set(names)) < len(names):
        raise invalid("SHOT", "deux fichiers portent le même nom : le manifeste les désigne par leur nom")
    toml = [f for f in files if f.suffix == ".toml"]
    if len(toml) != 1:
        raise invalid("MANIFEST", f"{t.label} : un dépôt de captures a un seul fichier TOML, le manifeste ([[shots]]), et les images")
    commit, found = manifest(read_text(toml[0]), [n for n in names if n != toml[0].name])
    if given:
        commit = commit_read(given, commit)
    found = tuple(
        (n, replace(s, config=s.config or t.reference)) for n, s in found
    )  # a capture that names no config is taken in the reference
    configured(found, dict(t.axes))
    by = {f.name: f for f in files}
    for n, _ in found:
        clip = video_named(n)  # the name picks the player in the console (`cardArtifactIsVideo`): it must tell the truth
        if not (is_video(_head(by[n])) and n.lower().endswith((".mp4", ".webm")) if clip else is_image(_head(by[n]))):
            raise invalid(
                "IMAGE",
                f"{n} n'est ni une image (PNG, JPEG, GIF, WebP) ni une vidéo (MP4, WebM) : ses octets ne disent pas ce que son nom dit",
            )
    ref = {"before": "origin/HEAD", "after": commit[:7]}
    return {by[n]: replace(s, ref=s.ref or ref[s.side]) for n, s in found}, commit


def _size(file: Path) -> int:
    """A file's size in bytes, read without reading the file; a missing file has none, the check that reads it says so."""
    try:
        return file.stat().st_size
    except FileNotFoundError:
        return 0
    except OSError as e:
        raise invalid("FILE", f"{file} : {e.strerror}") from None


def _head(file: Path, size: int = 12) -> bytes:
    """The first `size` bytes of a file: twelve tell an image."""
    if not file.is_file():
        raise not_found("FILE", f"pas de fichier {file}")
    try:
        with file.open("rb") as f:
            return f.read(size)
    except OSError as e:
        raise invalid("FILE", f"{file} : {e.strerror}") from None
