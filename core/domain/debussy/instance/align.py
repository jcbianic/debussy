"""align: the instance's root brought up to its remote, then what the new definition says taken up (ADR 0064 D5, card 331). The rule that
says what stops it is pure (`blockers`); the order is `align`'s: the check, the fetch, the fast-forward, then the caller follows the pin
if it moved, else what needs no restart is reloaded.

    blockers(s)          why the root is not aligned, one line each (empty: it may be): another branch than the remote's default, commits the
                         remote lacks, a tracked file modified, a file untracked in the definition (`boards/`, `agents/`, a `*.toml` of the root)
    left(s)              the untracked files that are not the definition's: listed, they stop nothing
    align(...)           the whole; `Aligned`, what it did"""

from __future__ import annotations

import fcntl
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path, PurePosixPath
from typing import Literal

from pydantic import Field

from debussy import git
from debussy.instance.upkeep import Reloaded
from debussy.kernel.errors import DomainError, refused
from debussy.kernel.views import View

LOCK = "align.lock"  # in the runtime's folder: one alignment at a time
DEFINITION = ("boards", "agents")  # the folders of the definition
DEPENDENCIES = ("pyproject.toml", "uv.lock")  # a merge that moves one of them takes the update's path, the pin moved or not


class Aligned(View):
    """What an alignment did: the root's commit before and after, the paths that changed, and what was taken up."""

    start: str
    end: str
    changed: list[str] = Field(default_factory=list)
    pin_before: str | None = None
    pin_after: str | None = None
    following: Literal["", "asked", "moved"] = (
        ""  # the pin moved: the update the caller asked or did (`follow`); then nothing is reloaded here
    )
    reloaded: Reloaded | None = None  # the pin did not move: what the reload did and found
    invalid: list[str] = Field(default_factory=list)  # the files of the definition that do not read, each with why: they stay as they were
    left: list[str] = Field(default_factory=list)  # untracked files outside the definition, which stopped nothing


def _in_definition(path: str) -> bool:
    p = PurePosixPath(path)
    return p.parts[0] in DEFINITION or (len(p.parts) == 1 and p.suffix == ".toml")


def blockers(s: git.Standing) -> list[str]:
    why = []
    if s.branch != s.default:
        why.append(f"la racine est sur la branche {s.branch}, pas sur {s.default}")
    if s.ahead:
        why.append(f"la racine a {s.ahead} commit(s) que le distant n'a pas")
    why += [f"fichier suivi modifié : {f}" for f in s.modified]
    why += [f"fichier non suivi dans la définition : {f}" for f in s.untracked if _in_definition(f)]
    return why


def left(s: git.Standing) -> list[str]:
    return [f for f in s.untracked if not _in_definition(f)]


@contextmanager
def _one_at_a_time(folder: Path) -> Iterator[None]:
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / LOCK).open("a") as f:
        try:
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise refused("ALIGN_BUSY", "un alignement est déjà en cours") from None
        yield


def align(
    root: Path,
    runtime: Path,
    pin: Callable[[], str | None],
    reload: Callable[[], Reloaded],
    follow: Callable[[str], Literal["asked", "moved"]],
) -> Aligned:
    """`root` aligned. `pin`: the version its `pyproject.toml` pins now (None: no tag); `reload`: the instance's reload; `follow(version)`: what
    the caller does for the pin that moved (it asks the update of the `debussy start` that runs, or does it here). REFUSED: `ALIGN_BLOCKED`
    (naming each cause), `ALIGN_BUSY`, `ALIGN_FETCH` (the remote does not answer)."""
    if not git.is_repository(root):
        raise refused("NO_REPOSITORY", "le dossier de l'instance n'est pas un dépôt git : rien à aligner")
    with _one_at_a_time(runtime):
        stands = git.standing(root)
        if why := blockers(stands):
            raise refused("ALIGN_BLOCKED", "la racine ne peut pas être alignée : " + " ; ".join(why))
        before = pin()
        if not git.refresh(root, prune=False):
            raise refused("ALIGN_FETCH", "le distant ne répond pas : la racine reste où elle est")
        moved = git.forward(root)
        after = pin()
        done = Aligned(start=moved.start, end=moved.end, changed=list(moved.paths), pin_before=before, pin_after=after, left=left(stands))
        if after is not None and (after != before or any(path in DEPENDENCIES for path in moved.paths)):
            return done.model_copy(update={"following": follow(after)})
        reloaded = reload()
        bad = [f"boards/{b.id}.toml : {b.why}" for b in reloaded.boards if b.state == "invalid"]
        bad += [f"agents/{a.id}.toml : {a.why}" for a in reloaded.agents if a.state == "invalid"]
        return done.model_copy(update={"reloaded": reloaded, "invalid": bad})


def ensure_not_behind(root: Path) -> None:
    """REFUSED `ROOT_BEHIND` when the remote has commits the root lacks: an update would write the pin over a file it does not have (the remote
    is fetched first; one that does not answer, or no repository, is no verdict: what follows says it)."""
    if not git.is_repository(root):
        return
    git.refresh(root, prune=False)
    try:
        behind = git.standing(root).behind
    except DomainError:
        return
    if behind:
        raise refused(
            "ROOT_BEHIND",
            f"la racine de l'instance a {behind} commit(s) de retard sur son distant : `debussy instance align` l'amène d'abord, puis la mise à jour",
        )
