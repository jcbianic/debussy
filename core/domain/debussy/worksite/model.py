"""model: what a worksite is, pure (ADR 0083): its place on the disk, and what its branch changed, read in every clone it works from.

Place      the owner's folder and its work folder for each repository, in the order the repositories were given
Server     a process launched on a work folder, as a person reads it: its state (`STATES`), port, times, why it is off or failed, the end of its log
Record     what the disk keeps of a server; `judge`: its transition, and the act it asks; `argv`, `until`, `shown`
exposed(lines)  whether a server listens beyond the loopback, from `lsof`'s lines; `said`: a server and its age, for a refusal
Drifted    how far a work folder is from the commit deposited: its `gap` (`at`, `ahead`, `modified`, `elsewhere`), by `gap(d)`
Changes    what a branch changed across the clones: the branch found, its files (those of a connected repository named by its id), its commit
merged(reads)   the `Changes` of the branch read in each clone, the first clone's files unprefixed, the first branch and commit found"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import Literal

from debussy.git import BranchChanges, Drift, FilePatch
from debussy.kernel import clock

STATES = ("off", "starting", "up", "failed")  # a server's state
START_WITHIN = 60.0  # the seconds a server may take to answer on its port before it has failed (`timeout`)
LIFETIME = 3600.0  # the seconds from its launch to its end of life (`Server.until`; the sweep stops a server that is up past it: `expired`)
CAP = 2  # the servers that live (`starting` or `up`) at once under one root: a third launch is refused
CHECK_EVERY = 60.0  # the seconds between two looks at the addresses a server listens on
TAIL = 20  # the lines of the end of its log that a server shows
GRACE = 5.0  # the seconds a group gets, once told to end, before it is killed
TAIL_MAX = 4000  # the characters of the end of a command's output that `Ran` keeps
Act = Literal["none", "write", "stop"]  # what a transition asks: nothing, the record written, the group ended then the record written


SITE_OPEN, SITE_CLEAR, SITE_CLONE = "site.open", "site.clear", "site.clone"  # the orders of the family `site` (ADR 0106)
SITE_ROOT, SITE_DIR = "runtime", "sites"  # a key at an atelier: `runtime:sites/<owner>[/<work>]`; its clones are `runtime:clones/<name>`


@dataclass(frozen=True)
class Place:
    home: str  # the owner's folder, out of any repository
    works: tuple[str, ...]  # a work folder per repository, in the order they were given, empty at its birth
    runner: str = ""  # the runner the folder is opened at, by an order (ADR 0106); empty: here, at the Hub


@dataclass(frozen=True)
class Changes:
    branch: str = ""  # the branch found, empty: none in any clone
    files: tuple[FilePatch, ...] = ()
    commit: str = ""  # the branch's last commit, the short id, of the first clone that has it
    reads: tuple[BranchChanges, ...] = ()  # what each clone said, in the order asked: its refs found or missing, and why
    fresh: tuple[bool, ...] = ()  # for each read, fetched under a minute before it (ADR 0103 D6); False: no fetch was made
    copied: tuple[str, ...] = ()  # for each read, the `owner/name` of the seat's copy it was read on; empty for a clone (ADR 0103 D6)


@dataclass(frozen=True)
class Released:
    """What a repository's tags say of its merged pull requests: the `tags`, oldest first, and for each merged pull request (by number)
    the first tag that holds its merge commit, empty when no tag does yet."""

    tags: tuple[str, ...] = ()
    pulls: Mapping[int, str] = field(default_factory=dict)


def merged(reads: Sequence[tuple[str, BranchChanges]]) -> Changes:
    """The branch read in each clone, by the prefix of its files (empty for the default repository, else the repository's id): its files
    together, a connected repository's prefixed (`api/src/x.py`), and the branch and the commit of the first clone that has one."""
    branch, files, commit = "", list[FilePatch](), ""
    for prefix, changes in reads:
        files += [replace(f, path=f"{prefix}/{f.path}") if prefix else f for f in changes.files]
        branch, commit = branch or changes.branch, commit or changes.commit
    return Changes(branch=branch, files=tuple(files), commit=commit, reads=tuple(c for _, c in reads))


@dataclass(frozen=True)
class Server:
    """A server as a person reads it. `off` (never launched, stopped or lost: `why` says which among `manual`, `expired`, `verdict`,
    `archive`, `stop`, `lost`), `starting`, `up`, or `failed` (`why`: `exit` with its `code`, `timeout`, `exposed`). Times are stamps, empty
    when unknown; `until` is the end of life set at the launch; `tail` is the last `TAIL` lines of its log."""

    name: str
    state: str = "off"
    port: int = 0
    started_at: str = ""
    up_at: str = ""
    until: str = ""
    why: str = ""
    code: int | None = None
    tail: tuple[str, ...] = ()
    within: int = int(START_WITHIN)  # the seconds it has to answer on its port


@dataclass(frozen=True)
class Ran:
    """A command run once, to its end or to its delay (`Worksites.once`): its `code` (None when it was ended for its delay), the end of its output (`TAIL_MAX`
    characters), whether it was `timed_out`, and the `seconds` it took."""

    code: int | None
    tail: str
    timed_out: bool
    seconds: float


@dataclass(frozen=True)
class Record:
    """What the disk keeps of a launched server: the process group's leader (`pid`, and its start time `lstart`, which is compared with the
    process's before anything is done to it), the port asked of the OS, the instants of its launch and of its answer (seconds since the epoch, 0: none), and its end."""

    state: str
    port: int
    pid: int
    lstart: str
    started: float
    up: float = 0.0
    why: str = ""
    code: int | None = None
    checked: float = 0.0  # when the addresses it listens on were last looked at (0: never)
    within: float = 0.0  # the seconds its launch was given to answer (a recipe's `ready`); 0: the Worksites' default


@dataclass(frozen=True)
class Drifted:
    """A work folder against the commit deposited: `gap` says it in a word, the rest are git's figures (`Drift`)."""

    gap: str
    head: str
    ahead: int | None
    modified: int


def gap(d: Drift) -> str:
    """What separates a folder from the commit deposited, in one word: `modified` (files changed or not tracked: it wins, it is what
    the Director would see), else `elsewhere` (the commit is no ancestor of the folder's HEAD: a branch rebased since), else `ahead`
    (commits on top of it), else `at`."""
    return "modified" if d.modified else "elsewhere" if d.ahead is None else "ahead" if d.ahead > 0 else "at"


def argv(run: Sequence[str], port: int) -> list[str]:
    """The command with `{port}` replaced by the port, as a word or inside one."""
    return [word.replace("{port}", str(port)) for word in run]


def until(r: Record) -> float:
    """The instant a server launched as `r` is to end, whatever it does: its launch plus `LIFETIME`."""
    return r.started + LIFETIME


def exposed(lines: Sequence[str]) -> bool:
    """Whether a server listens beyond the loopback, from the lines of `lsof -Fn` (`n<address>:<port>` among others): one address that is
    not 127.x, `::1` or `localhost` is enough."""
    for line in lines:
        if line.startswith("n"):
            host = line[1:].rsplit(":", 1)[0]
            if not (host.startswith("127.") or host in ("[::1]", "localhost")):
                return True
    return False


def said(key: str, name: str, started: float, now: float) -> str:
    """A server as a refusal names it: `171/app (34 min)`, its age in whole minutes."""
    return f"{key}/{name} ({int(max(0.0, now - started) // 60)} min)"


def judge(
    r: Record,
    alive: bool,
    rc: int | None,
    answers: bool,
    now: float,
    within: float = START_WITHIN,
    *,
    same: bool = True,
    exposed: bool = False,
) -> tuple[Record, Act]:
    """The transition of a record that is `starting` or `up`, given what was observed: whether its group `alive`, whether the leader is
    the one recorded (`same`: its start time), the return code its leader wrote when the command ended by itself (`rc`), whether its
    port `answers`, whether it listens beyond the loopback (`exposed`), and `now`. A leader that is not the one recorded is `off`
    (`lost`) and nothing is stopped: the pid is another's. A command that ended is `failed` (`exit`, its code) and its group is ended; a
    leader gone with no code is `off` (`lost`); one that listens out of the loopback is `failed` (`exposed`) and ended; an `up` server
    past its end of life is `off` (`expired`) and ended; a `starting` server whose port answers is `up`, one that has not by `within`
    seconds is `failed` (`timeout`) and ended. Any other record stays as it is."""
    if r.state not in ("starting", "up"):
        return r, "none"
    if not same:
        return replace(r, state="off", why="lost"), "write"
    if rc is not None:
        return replace(r, state="failed", why="exit", code=rc), "stop"
    if not alive:
        return replace(r, state="off", why="lost"), "write"
    if exposed:
        return replace(r, state="failed", why="exposed"), "stop"
    if r.state == "up" and now >= until(r):
        return replace(r, state="off", why="expired"), "stop"
    if r.state == "starting":
        if answers:
            return replace(r, state="up", up=now), "write"
        if now - r.started > within:
            return replace(r, state="failed", why="timeout"), "stop"
    return r, "none"


def shown(name: str, r: Record | None, log: str, within: float = START_WITHIN) -> Server:
    """The server `r` keeps (none: never launched) as a person reads it, with the end of its `log` and the seconds it has `within`."""
    if r is None:
        return Server(name, within=int(within))
    return Server(
        name=name,
        state=r.state,
        port=r.port,
        started_at=clock.stamp(r.started),
        up_at=clock.stamp(r.up) if r.up else "",
        until=clock.stamp(until(r)),
        why=r.why,
        code=r.code,
        tail=tuple(log.splitlines()[-TAIL:]),
        within=int(within),
    )
