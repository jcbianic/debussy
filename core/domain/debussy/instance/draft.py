"""draft: the instance's draft, a worktree of its repository (`<runtime>/draft`, branch `debussy/draft`) where what Debussy writes of the
definition waits, one commit a gesture, until it is published (ADR 0063 D3 amended, card 331). It is the second adapter of the kernel's
`Draft` (the first, `InPlace`, writes where the definition is read).

    Worktree(root, runtime, gh)   the draft of the repository whose folder is `root`, kept in `runtime`
    .folder                       its folder, where it is or would be: no git, nothing made (what a read looks at, `Gestures.seen`)
    .root                         its folder, the worktree made or put back on `origin/<default>` when nothing waits in it; REFUSED `DRAFT_BUSY`
                                  while an agent resolves the draft (the verb has written nothing yet)
    .record(paths, said, caller)  the gesture a commit, signed by `caller` on each path (`kernel/signature.py`); REFUSED `DRAFT_BUSY` while an agent resolves the draft
    .take()                       the publication asked, taken (`take(runtime)`, which also takes one where the instance keeps no draft)
    .removed()                    the paths the draft deletes (a board's file deleted and not yet published)
    .waiting()                    the subjects of what waits, oldest first
    .stamp()                      where the draft stands, by `stat` alone: its two files under the runtime and its worktree (`git.stamp`)
    .publish()                    what waits pushed, opened as a pull request and merged (a squash): `Published`; REFUSED `NOTHING_TO_PUBLISH`,
                                  `CONFLICT` (the draft stays), `DRAFT_BUSY`, `DRAFT_WRITING` (a verb is writing), `GITHUB`. The root is aligned by the caller, which has the pin's `follow`

One lock, a file of the runtime, holds the draft's put-back, a record and a publication: the CLI, the gateway and the `debussy start` write the
same draft. A verb writes between `.root` and `.record`, outside the lock: so `.root` refuses a draft being resolved before the verb changes
anything, and a publication refuses (`DRAFT_WRITING`) while a file is written and not yet recorded, rather than erase it."""

from __future__ import annotations

import fcntl
import json
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path
from typing import Literal

from pydantic import Field

from debussy import git
from debussy.instance.attention import Change
from debussy.kernel.caller import Caller, is_director
from debussy.kernel.clock import now
from debussy.kernel.errors import refused
from debussy.kernel.signature import signed
from debussy.kernel.stamp import stat_stamp
from debussy.kernel.views import View

BRANCH = "debussy/draft"  # Debussy's alone: one constant
FOLDER = "draft"
LOCK = "draft.lock"
PUBLISH = "PUBLISH"
PUBLISHED = "PUBLISHED"


class Outcome(View):
    """How a publication the Director's gesture asked went: `publishing`, `published` (the pull request merged and the root aligned),
    `conflict` (the draft stays; `url` is the pull request that stays open; `why` is empty when the Instance Steward is called, else why it
    could not be), `align_refused` (merged, the root not aligned: `blockers` say why),
    or `failed`. After an alignment, `invalid` are the files of the definition that do not read, `restart` what only a restart applies and
    `following` the update the alignment asked or did (they come from the alignment, `at` is when the outcome was kept)."""

    state: Literal["publishing", "published", "conflict", "align_refused", "failed"]
    title: str = ""
    url: str = ""
    why: str = ""
    at: str = ""
    invalid: list[str] = Field(default_factory=list)
    blockers: list[str] = Field(default_factory=list)
    restart: list[Change] = Field(default_factory=list)
    following: Literal["", "asked", "moved"] = ""


def take(runtime: Path) -> bool:
    """The publication asked in `runtime`, taken: the request is removed. False when none was asked. Also what takes a request where the
    instance keeps no draft: nobody could publish it, and the loop of `debussy start` wakes for as long as it is there."""
    try:
        (runtime / PUBLISH).unlink()
    except FileNotFoundError:
        return False
    return True


def title(subjects: Sequence[str]) -> str:
    """A pull request's title from what waits: the subject of one gesture, else the first and how many more."""
    return subjects[0] if len(subjects) == 1 else f"{subjects[0]} (+{len(subjects) - 1})"


def body(messages: Sequence[str]) -> str:
    """What a publication's commit says under its title, so that no signature is lost: what follows the subject of one gesture, else each
    message whole."""
    if len(messages) == 1:
        return messages[0].partition("\n")[2].strip()
    return "\n\n".join(f"* {m}" for m in messages)


def _subject(message: str) -> str:
    return message.partition("\n")[0]


class Worktree:
    def __init__(self, root: Path, runtime: Path, gh: git.Gh):
        self._repo, self._runtime, self._gh = root, runtime, gh
        self._folder = runtime / FOLDER

    @property
    def folder(self) -> Path:
        return self._folder

    @contextmanager
    def _one_at_a_time(self) -> Iterator[None]:
        self._runtime.mkdir(parents=True, exist_ok=True)
        with (self._runtime / LOCK).open("a") as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            yield

    @property
    def root(self) -> Path:
        with self._one_at_a_time():
            git.drafted(self._repo, self._folder, BRANCH)
            self._unless_busy("le geste attend qu'elle soit finie")
        return self._folder

    def _unless_busy(self, then: str) -> None:
        if git.busy(self._folder):
            raise refused("DRAFT_BUSY", f"le brouillon est en cours de résolution : {then}")

    def record(self, paths: Sequence[str], said: str, caller: Caller) -> None:
        with self._one_at_a_time():
            self._unless_busy("le geste attend qu'elle soit finie")
            git.record(self._folder, list(paths), signed(said, caller, paths))
        if is_director(caller):  # the Director's gesture is published by the `debussy start` that runs, or by the next one
            self.ask()

    def ask(self) -> None:
        self._runtime.mkdir(parents=True, exist_ok=True)
        (self._runtime / PUBLISH).write_text("")

    def take(self) -> bool:
        """The publication asked, taken: the request is removed. False when none was asked."""
        return take(self._runtime)

    def asked(self) -> bool:
        return (self._runtime / PUBLISH).exists()

    def keep(self, outcome: Outcome) -> Outcome:
        """The outcome kept, stamped with the time."""
        stamped = outcome.model_copy(update={"at": now()})
        self._runtime.mkdir(parents=True, exist_ok=True)
        (self._runtime / PUBLISHED).write_text(stamped.model_dump_json())
        return stamped

    def outcome(self) -> Outcome | None:
        try:
            return Outcome.model_validate(json.loads((self._runtime / PUBLISHED).read_text()))
        except OSError, ValueError:
            return None

    def removed(self) -> set[str]:
        return git.removed(self._folder)

    def published(self, path: str) -> str | None:
        return git.published(self._folder, path)

    def waiting(self) -> list[str]:
        return [_subject(m) for m in git.pending(self._folder, BRANCH)]

    def stamp(self) -> str:
        return stat_stamp([self._runtime / PUBLISH, self._runtime / PUBLISHED]) + git.stamp(self._folder)

    def publish(self) -> git.Published:
        with self._one_at_a_time():
            self._unless_busy("il se publie quand elle est finie")
            if written := git.dirty(self._folder):
                raise refused(
                    "DRAFT_WRITING",
                    "un geste écrit dans le brouillon : il se publie quand il l'a enregistré ("
                    + ", ".join(written)
                    + "); un geste abandonné se jette en rétablissant ces fichiers dans "
                    + str(self._folder),
                )
            messages = git.pending(self._folder, BRANCH)
            if not messages:
                raise refused("NOTHING_TO_PUBLISH", "le brouillon est vide : rien n'attend")
            subjects = [_subject(m) for m in messages]
            return git.publish(self._repo, self._folder, BRANCH, title(subjects), body(messages), self._gh)
