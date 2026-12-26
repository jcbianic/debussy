import atexit
import contextlib
import dataclasses
import functools
import gc
import itertools
import json
import os
import shutil
import sqlite3
import stat
import subprocess
import sys
import tempfile
import threading
import time
import warnings
from collections.abc import Callable, Container, Iterator
from contextlib import AbstractContextManager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from importlib.util import source_hash
from pathlib import Path
from types import FrameType
from typing import Any, cast

import pytest
from _pytest.assertion import rewrite

from debussy import account, build, instance, runtime
from debussy import library as fonds
from debussy.agent import Assignments
from debussy.agent.templates import PACKAGE as TEMPLATES
from debussy.agent.templates import Templates
from debussy.board import FUNCTIONS, THREADS, BoardFiles, Boards, confined, grammar, post_of
from debussy.build import Debussy, card_history, card_jobs, marking, named_stages, waking
from debussy.card import Cards, CardView, NewCard
from debussy.documents import Documents
from debussy.git import Issue, Pull, Tree
from debussy.git import clone as git_clone
from debussy.git import history as git_history
from debussy.git import pulled as pulled_at
from debussy.git import tree as git_tree
from debussy.host import Host, Reading
from debussy.ids import Ids, is_issued
from debussy.journal import Journal
from debussy.kernel import director
from debussy.kernel.caller import Caller
from debussy.kernel.errors import DomainError, not_found, refused
from debussy.kernel.extension import Extensions
from debussy.kernel.instance import Archive, read, routines_live
from debussy.kernel.settings import Settings
from debussy.kernel.sqlite import Ledger
from debussy.kernel.stamp import stat_stamp
from debussy.library import FILE, Upstream, inverted
from debussy.plan import Plan
from debussy.queue import FakeExecutor, Pressure, Queue
from debussy.runners import Runners
from debussy.schema import MIGRATIONS, open_ledger
from debussy.session import FakeAgent, Sessions
from debussy.session.claude import READER
from debussy.session.harnesses import Harnesses
from debussy.session.remote import Remote
from debussy.worksite import Worksites
from debussy_gateway.lanes import in_lane

# What stands at the exit goes with the process, as in `debussy` (`debussy_cli.app.main`): the interpreter would walk it once more first.
atexit.register(gc.freeze)

# The Director's password is hashed 32 times lighter in the tests (about 3 ms, not 100): a hash keeps its cost, which `opens` reads back.
director.SCRYPT = (2**10, 8, 1)

# git, as the suite runs it, reads none of the machine's configuration: a person's signing (`commit.gpgsign`, a program for each commit),
# hooks or templates (`init.templateDir`: some fifteen files copied by each `git init`) would slow it or change what it does. Its own file
# says who commits, copies no template, and starts no housekeeping (`git maintenance`, after some 200 of the suite's commits and fetches).
_GIT = Path(tempfile.mkdtemp(prefix="debussy-git-"))
atexit.register(shutil.rmtree, _GIT, True)
(_GIT / "templates").mkdir()
(_GIT / "config").write_text(
    f"[user]\n\tname = t\n\temail = t@example.org\n[init]\n\ttemplateDir = {_GIT / 'templates'}\n"
    "[maintenance]\n\tauto = false\n[gc]\n\tauto = 0\n"
)
# Typer draws its help in colour, at a fixed width, when it sees one of these (GitHub Actions sets the first): the tests read the help as plain
# text, so the suite never sees them. Typer reads them when it is imported, hence here, before the first test imports it.
for _forcing in ("GITHUB_ACTIONS", "FORCE_COLOR", "PY_COLORS"):
    os.environ.pop(_forcing, None)
os.environ.setdefault("DEBUSSY_MISTRAL_API", "http://127.0.0.1:9/v1")  # nothing answers there: no test reaches Mistral (ADR 0020 D12)
os.environ.update(GIT_CONFIG_GLOBAL=str(_GIT / "config"), GIT_CONFIG_NOSYSTEM="1")

# The extensions' packages (extensions/<name>/debussy_<name>/) are importable by their tests, which run with the core's.
for _ext in sorted((Path(__file__).resolve().parents[1] / "extensions").glob("*/debussy_*")):
    sys.path.insert(0, str(_ext.parent))

# The edges' harnesses (fixtures; modules of their own, no new `conftest`: mypy would take them for one module).
for _tests in ("cli", "gateway", "tools"):
    sys.path.insert(0, str(Path(__file__).resolve().parent / _tests / "tests"))
pytest_plugins = ["cli_harness", "gateway_harness", "proves_plugin", "pytester"]


WORDS = {f.stem for f in TEMPLATES.glob("*.toml")}


class FixtureIds(Ids):
    """The registry of the suite's World. A fixture names its boards and agents by readable words (`ravel`, `lead`) that nothing emitted:
    the first time one is asked about, it is inscribed (`adopt`, ADR 0076) as the kind asked, as `define` does for a board. An id at the
    form of an emitted one with a digit in it (`k7m2qx`; `keeper` is a word that fits the form) is left as it is, and so is a template's word (`archivist`) unless a file of the instance's `agents/` bears it
    (a fixture's agent of that name); so that what they stand for is still tested. A test of
    the refusal of a hand-written file asks a plain `Ids` over a ledger of its own."""

    def __init__(self, ledger: Any, agents: Path | None = None):
        super().__init__(ledger)
        self._agents = agents
        self.lenient = True  # a test of the refusal or of the migration of words turns it off

    def known(self, id: str, kind: str) -> bool:
        return super().known(id, kind) or self._inscribes(id, kind)

    def admits(self, id: str, kind: str) -> bool:
        return self.known(id, kind) or super().admits(id, kind)

    def _inscribes(self, id: str, kind: str) -> bool:
        """Whether `id`, that the registry has not said of `kind`, is a fixture's word (see the class): inscribed now."""
        with self._lock:
            if not self.lenient or (is_issued(id) and any(c.isdigit() for c in id)):
                return False
            if id in WORDS and not (self._agents is not None and (self._agents / f"{id}.toml").is_file()):
                return False
            if self._store.has(id) is not None:
                return False
            self.adopt([id], kind)
            return True


# The ledger's lock guards its connection (kernel/sqlite.py): production code reads or writes the ledger only with it held, and calls
# what is slow and outside it (a process, a file, the network) only with it released. The whole suite holds both: every ledger a test
# opens has its connection watched (`Watched`), and the World's adapters outside the ledger check the lock is free (`outside`). A
# breach is noted, not raised (a production `except` could swallow it), and fails the test that made it (`_ledger_rules`).
FAULTS: list[str] = []
REPOSITORY = Path(__file__).resolve().parents[1]


def held(lock: Any) -> bool:
    """Whether this thread holds `lock` (re-entrant: a brick may call a brick below it while it holds it)."""
    return bool(lock._is_owned())


def _of_a_test(frame: FrameType) -> bool:
    file = frame.f_code.co_filename
    return file.startswith(str(REPOSITORY)) and "/.venv/" not in file


def unlocked_use(frame: FrameType | None) -> str | None:
    """What used the connection without its lock, from `frame` out, when that is a breach, else None. Walking out, the frames of
    libraries are passed and a test's frame ends the walk: the outermost production frame met is the entry. A test may use a store or
    the ledger alone (the entry is one of them); production code that entered by anything else should have held the lock."""
    entry = culprit = None
    while frame is not None:
        module = str(frame.f_globals.get("__name__", ""))
        if module.startswith("debussy"):
            entry = f"{module}.{frame.f_code.co_qualname}"
            if culprit is None and not (module == "debussy.kernel.sqlite" or module.endswith(".store")):
                culprit = f"{entry} (line {frame.f_lineno})"
        elif _of_a_test(frame):
            break
        frame = frame.f_back
    return None if culprit is None or entry is None else f"{culprit}, entered by {entry}"


CENSUS: list[str] = []  # what ran in a `reading()` scope that is a write: a `transaction()` opened, or a statement `query_only` refused


def _where(frame: FrameType | None) -> str:
    """The test that is running, and the production frames from `frame` out (the callers of what wrote)."""
    calls = []
    while frame is not None:
        if str(frame.f_globals.get("__name__", "")).startswith("debussy"):
            calls.append(f"{frame.f_code.co_qualname}")
        frame = frame.f_back
    return f"{os.environ.get('PYTEST_CURRENT_TEST', '?').split(' ')[0]} via {' < '.join(calls[:6])}"


def _fixture_adopts(frame: FrameType | None) -> bool:
    """Whether a transaction is `FixtureIds` inscribing a fixture's word: the suite's doing, which production's `Ids.known` never does."""
    while frame is not None:
        if frame.f_code is FixtureIds._inscribes.__code__:
            return True
        frame = frame.f_back
    return False


class Watched:
    """A ledger's connection, watched: production code that uses it without the ledger's lock is a breach (`unlocked_use`)."""

    def __init__(self, db: Any, lock: Any):
        self._db, self._lock = db, lock

    def _check(self) -> None:  # a read apart is on its thread's own connection: the lock is none of its business
        if not held(self._lock) and not self._lock._apart() and (use := unlocked_use(sys._getframe(2))):
            FAULTS.append(f"the ledger used without its lock: {use}")

    def execute(self, *args: Any) -> Any:
        self._check()
        try:
            return self._db.execute(*args)
        except sqlite3.OperationalError as e:
            if "readonly" in str(e):  # a write on a reader's connection, outside a transaction (`query_only`)
                CENSUS.append(f"query_only: {args[0].split(None, 3)[:3]} in {_where(sys._getframe(1))}")
            raise

    def executemany(self, *args: Any) -> Any:
        self._check()
        return self._db.executemany(*args)

    def __getattr__(self, name: str) -> Any:
        return getattr(self._db, name)


class Played:
    """GitHub played by the world (`GitHub`): each verb reads what the world holds, watched like the executor's (`outside`)."""

    def __init__(self, ledger: Ledger, world: Any):
        self._ledger, self._world = ledger, world

    def issues(
        self, repository: str, state: str, assignee: str = "", milestone: str = "", fresh: bool = False, labels: tuple[str, ...] = ()
    ) -> tuple[Issue, ...]:
        return outside(self._ledger, "GitHub", self._world._issues, network=True)(repository, state, assignee, milestone, fresh, labels)  # type: ignore[no-any-return]

    def pull(self, url: str, fresh: bool = False) -> Pull | None:
        return outside(self._ledger, "GitHub's pull requests", self._world._pull, network=True)(url, fresh)  # type: ignore[no-any-return]

    def pulls(self, repository: str, labels: tuple[str, ...], assignee: str = "", fresh: bool = False) -> tuple[Pull, ...]:
        return outside(self._ledger, "GitHub's pull request lists", self._world._pulls, network=True)(repository, labels, assignee, fresh)  # type: ignore[no-any-return]

    def merges(self, repository: str, fresh: bool = False) -> dict[int, str]:
        return outside(self._ledger, "GitHub's merged pull requests", self._world._merges, network=True)(repository, fresh)  # type: ignore[no-any-return]


def outside(ledger: Ledger, what: str, f: Any, *, noted: bool = True, network: bool = False) -> Any:
    """`f`, slow and outside the ledger (a process, a file, the network), watched: called with the ledger's lock held, a breach; called
    while `touching()` is open, noted there (`noted=False`: a read of the ledger itself, through another brick, or a `stat`, which only the
    first watch applies to). `network`: the network played, which a read in the readers' lane never reaches (`unlaned`)."""

    def call(*args: Any, **kwargs: Any) -> Any:
        if held(ledger.lock):
            FAULTS.append(f"{what} called with the ledger's lock held")
        if network:
            unlaned(what)
        if noted and TOUCHED:
            TOUCHED[-1].append(what)
        return f(*args, **kwargs)

    return call


# What is touched outside the ledger while `touching()` is open: the World's adapters called (`outside`), and the files opened or listed
# and the processes started, which Python's audit events say (an import is not counted: a module read the first time it is needed).
TOUCHED: list[list[str]] = []
AUDITED = {"open", "os.listdir", "os.scandir", "glob.glob", "glob.glob/2", "subprocess.Popen", "os.posix_spawn", "os.system"}


def _importing(frame: FrameType | None) -> bool:
    """Whether `frame` runs for the import system or for coverage, not for the code under test: an import opens its module's file, and
    coverage reads a file's source when it first measures a branch of it, in whichever test gets there first."""
    while frame is not None:
        name = frame.f_code.co_filename
        if name.startswith("<frozen importlib") or f"{os.sep}coverage{os.sep}" in name:
            return True
        frame = frame.f_back
    return False


# A GET in the readers' lane (`debussy_gateway.lanes`) waits on the ledger alone: a process it started or a connection it made would hold
# every other read of the gateway up while it waits. Such a GET is read beside the lane, its path in `lanes.OUTSIDE` with its why.
UNLANED = {"subprocess.Popen", "os.posix_spawn", "os.system", "socket.connect"}


def unlaned(what: str) -> None:
    """A fault when `what` (a process, the network) is reached by a read in the readers' lane."""
    if path := in_lane.get():
        FAULTS.append(f"GET {path}, in the readers' lane, reached {what}: it belongs in debussy_gateway.lanes.OUTSIDE")


def _audit(event: str, args: tuple[Any, ...]) -> None:
    if event in UNLANED:
        unlaned(f"{event} {args[1] if event == 'socket.connect' else args[0]}")
    if TOUCHED and event in AUDITED and not _importing(sys._getframe(1)):
        TOUCHED[-1].append(f"{event} {args[0]}" if args else event)


sys.addaudithook(_audit)


def git(repo, *args) -> str:
    """`git -C repo args`, as a test's committer; its stdout."""
    done = subprocess.run(
        ["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t", *args], check=True, capture_output=True, text=True
    )
    return done.stdout


# The repositories the tests start from are the same in each: git makes one once a worker (some twenty processes, 25 ms of CPU, for a clone
# and two commits), and every test, the first one too, is given its own, written from memory (half a millisecond). What is kept is bytes, which
# no test can change, under all it depends on: who makes it, from what, and what git reads of the environment.
Kept = tuple[tuple[str, int, tuple[bytes, ...]], ...]  # a folder's paths, each with its mode and its content
_KEPT: dict[Any, Kept] = {}
# Of a repository's folder, what need not be asked: its objects, which all the rest of it names (its refs, its index, its logs).
_BUT_OBJECTS = {"objects"}


def _held(folder: Path, named: Path, but: Container[str] = ()) -> Kept:
    """What `folder` holds (nothing when it is none), less its entries `but`, each content cut wherever it names `named`: a clone names its
    origin, a worktree its repository."""
    found, left = [], [""] if folder.is_dir() else []
    while left:
        under = left.pop()
        for e in os.scandir(f"{folder}/{under}"):
            if under or e.name not in but:
                path, mode, content = f"{under}{e.name}", e.stat(follow_symlinks=False).st_mode, b""
                if stat.S_ISDIR(mode):
                    left.append(f"{path}/")
                else:
                    content = os.fsencode(os.readlink(e.path)) if stat.S_ISLNK(mode) else Path(e.path).read_bytes()
                found.append((path, mode, tuple(content.split(os.fsencode(named)))))
    return tuple(sorted(found))


def _written(kept: Kept, at: Path, named: Path) -> None:
    """What was held, over what `at` has, `named` in place of the path it was cut at."""
    at.mkdir(parents=True, exist_ok=True)
    for path, mode, cut in kept:
        to, content = f"{at}/{path}", os.fsencode(named).join(cut)
        if stat.S_ISDIR(mode):
            os.makedirs(to, exist_ok=True)
            continue
        with contextlib.suppress(FileNotFoundError):
            os.unlink(to)
        if stat.S_ISLNK(mode):
            os.symlink(content, to)
        else:
            fd = os.open(to, os.O_WRONLY | os.O_CREAT | os.O_EXCL, stat.S_IMODE(mode))
            os.write(fd, content)
            os.close(fd)


def _once(what: Any, make: Callable[[], Kept]) -> Kept:
    """What `make` gives, asked once a worker for `what` and what git reads of the environment: which git, its configuration, a date."""
    key = (what, *((k, v) for k, v in os.environ.items() if k == "PATH" or k.startswith("GIT_")))
    if key not in _KEPT:
        kept = make()
        assert kept, f"nothing was made for {what[0].__name__}"  # a git some test patched says it is done and has written nothing
        _KEPT[key] = kept
    return _KEPT[key]


def built(at: Path, build: Callable[..., object], *args: Any) -> Path:
    """`at`, given what `build(folder, *args)`, a function of a module, makes in an empty folder: the repositories a test starts from."""

    def make() -> Kept:
        with tempfile.TemporaryDirectory() as folder:
            build(here := Path(folder).resolve(), *args)
            held = _held(here, here)
        named = [path for path, _, cut in held if len(cut) > 1 and ".git/" not in f"{path}/"]
        assert not named, f"`{build.__name__}` names its folder in {named}: committed, each test's would name the folder it was made in"
        return held

    kept = _once((build, args), make)
    assert not any((at / path).exists() for path, _, _ in kept if "/" not in path), f"{at} has some of what `{build.__name__}` makes"
    _written(kept, at, at)
    return at


def committed(root: Path, message: str = "all") -> str:
    """All `root` holds committed, on its `main` (its repository begun when it has none); that commit."""
    repository = root / ".git"

    def make() -> Kept:
        if not repository.is_dir():
            git(root, "init", "-q", "-b", "main")
        git(root, "add", "-A"), git(root, "commit", "-q", "-m", message)
        return _held(repository, root)

    files = _held(root, root, {".git"})
    # git's objects hold a file whole: one that names its folder is another file in another folder
    whose = root if any(len(cut) > 1 for *_, cut in files) else None
    before = _held(repository, root, _BUT_OBJECTS)
    after = _once((committed, message, before, files, whose), make)
    _written(after, repository, root)
    for path in {path for path, *_ in before} - {path for path, *_ in after}:  # what git took away: the head of a merge it ended
        (repository / path).unlink(missing_ok=True)
    return (repository / "refs" / "heads" / "main").read_text().strip()


def _shallow(origin: Path, at: Path) -> None:
    git_clone(f"file://{origin}", at)


def _whole(origin: Path, at: Path) -> None:
    git(origin, "clone", "-q", str(origin), str(at))


def cloned(origin: Path, at: Path, clone: Callable[[Path, Path], None] = _shallow) -> None:
    """`at` as `clone` makes it of the repository `origin`: a library's copy, as Debussy takes it, or `_whole`."""

    def make() -> Kept:
        clone(origin, at)
        return _held(at, origin)

    if at.is_dir() and any(at.iterdir()):
        clone(origin, at)  # git refuses a folder in use, and says so: what is kept would be written over it
    repository = origin / ".git" if (origin / ".git").is_dir() else origin
    _written(_once((clone, _held(repository, origin, _BUT_OBJECTS)), make), at, origin)


def landed(repo: Path, files: dict[str, str], message: str, branch: str = "main") -> None:
    """A commit of `files` on the branch `branch` of `repo`, bare or on another branch: neither a clone nor a push."""
    said = f"commit refs/heads/{branch}\ncommitter t <t@t> now\ndata {len(message.encode())}\n{message}\n"
    said += f"from refs/heads/{branch}^0\n" if (repo / "refs" / "heads" / branch).exists() else ""
    said += "".join(f"M 100644 inline {name}\ndata {len(text.encode())}\n{text}\n" for name, text in files.items())
    run = ["git", "-C", str(repo), "fast-import", "--quiet", "--date-format=now"]
    subprocess.run(run, input=said.encode(), check=True, capture_output=True)


def sub_cards(cards: Cards, mother: int | str, *subs: str | tuple[str, str], caller: Caller | None = None) -> list[CardView]:
    """`mother`'s sub-cards born in order on its board, each a title or a (title, type), as a test lays its decor."""
    board = cards.get(str(mother)).card.board
    named = [s if isinstance(s, tuple) else (s, "") for s in subs]
    births = [NewCard(title=t, type=kind, board=board, parent=int(mother)) for t, kind in named]
    return [cards.create(b, caller) if caller else cards.create(b) for b in births]


def seen_of(cards, card) -> int:
    """The last place of the card's journal, what a Director who has just read the card has seen (`Decide.seen`, ADR 0102)."""
    return int(cards.get(str(card)).seen)


def _card_branch(repo, card):
    git(repo, "init", "-q", "-b", "main")
    (repo / ".git" / "info").mkdir(exist_ok=True)
    (repo / ".git" / "info" / "exclude").write_text("boards/\nruntime/\n")  # the world's, which are in the same folder
    (repo / "a.py").write_text("one\ntwo\nthree\n")
    git(repo, "add", "."), git(repo, "commit", "-qm", "base")
    git(repo, "update-ref", "refs/remotes/origin/main", "HEAD")
    git(repo, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/main")
    git(repo, "checkout", "-q", "-b", f"card-{card}-sujet")
    (repo / "a.py").write_text("one\ndeux\nthree\n")
    (repo / "b.py").write_text("x\ny\n")
    git(repo, "add", "-A"), git(repo, "commit", "-qm", "work")


def card_branch(world, card):
    """Gives card `card` a branch in its board's clone (the world's folder, a repository): `a.py` kept, `two` replaced by `deux` (line 2
    of each side), and `b.py` added with `x` and `y`. Returns the repository."""
    return built(world.folder.parent, _card_branch, str(card))


def tree_of(root: Path) -> Tree:
    """The tree of a repository as the module Git reads it now: what a measure of a card is written from."""
    found = git_tree(root)
    assert found is not None
    return found


@contextlib.contextmanager
def statted(folder: Path) -> Iterator[list[str]]:
    """The `stat`s of the files under `folder` inside, by path, in order: what a read that opens nothing still asks of the file system
    (no audit event says it)."""
    stat, seen = os.stat, []
    under = str(folder)

    def counted(path: Any, *args: Any, **kwargs: Any) -> Any:
        if isinstance(path, (str, os.PathLike)) and os.fspath(path).startswith(under):
            seen.append(os.fspath(path))
        return stat(path, *args, **kwargs)

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(os, "stat", counted)
        yield seen


@contextlib.contextmanager
def touching() -> Iterator[list[str]]:
    """What is touched outside the ledger inside: the World's adapters called, the files opened or listed, the processes started."""
    TOUCHED.append([])
    try:
        yield TOUCHED[-1]
    finally:
        TOUCHED.pop()


@pytest.hookimpl(wrapper=True)
def pytest_collection() -> Iterator[None]:
    """The tests collected are half a million objects that live as long as the process: the collector, which would walk them again and again
    while they are made, then at each of its full rounds, is off until they stand and never sees them after."""
    gc.freeze()
    gc.disable()
    collected = yield
    gc.collect()  # what pytest let go: 200 000 objects more
    gc.freeze()
    gc.enable()
    return collected


def pytest_sessionstart(session: pytest.Session) -> None:
    """Pytest rewrites the asserts of each test module once and keeps the result in `__pycache__`: 16 s of CPU for the suite's 460 on a
    fresh checkout (the CI, a new worktree), which each worker spent at the same moment as the others, on the same modules. Each rewrites
    its share first, then collects them all, the others' share by then written."""
    config = session.config
    worker, state = getattr(config, "workerinput", None), config.stash.get(rewrite.assertstate_key, None)
    if worker is None or state is None or sys.dont_write_bytecode:
        return
    asked = [Path(arg.split("::")[0]) for arg in config.args]
    modules = {file.resolve() for at in asked for file in (at.rglob("test_*.py") if at.is_dir() else [at]) if file.is_file()}
    for file in sorted(modules, key=lambda f: (f.stat().st_size, f))[int(worker["workerid"][2:]) :: worker["workercount"]]:
        kept = rewrite.get_cache_dir(file) / f"{file.stem}{rewrite.PYC_TAIL}"
        if not kept.exists() or kept.read_bytes()[8:16] != source_hash(file.read_bytes()):  # the hash of the source it was made from
            rewrite.try_makedirs(kept.parent)
            # One that does not compile, or warns, is left to its collection: it says so there, of that module, and the others' tests run.
            with contextlib.suppress(SyntaxError, Warning), warnings.catch_warnings(action="error"):
                made_from, code = rewrite._rewrite_test(file, config)
                rewrite._write_pyc(state, code, made_from, kept)


@pytest.fixture(autouse=True, scope="session")
def _watched_ledgers():
    """Every ledger opened during the suite, its connection watched."""
    opened = Ledger.__init__

    def watched(self: Ledger, *args: Any, **kwargs: Any) -> None:
        opened(self, *args, **kwargs)
        self.db = cast(sqlite3.Connection, Watched(self.db, self.lock))

    transaction = Ledger.transaction

    def counted(self: Ledger) -> AbstractContextManager[None]:
        if self.lock._reading.get() and not _fixture_adopts(sys._getframe(1)):
            CENSUS.append(f"transaction: {_where(sys._getframe(1))}")
        return transaction(self)

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(Ledger, "__init__", watched)
        patch.setattr(Ledger, "transaction", counted)
        patch.setattr(Ledger, "_migrate", _copied)
        yield
    if (census := os.environ.get("DEBUSSY_TEST_CENSUS")) and CENSUS:
        with open(census, "a") as out:
            out.write("\n".join(dict.fromkeys(CENSUS)) + "\n")


@pytest.fixture(autouse=True, scope="session")
def _an_unloaded_machine():
    """The queue of a real composition (`build.build`) reads the machine unloaded: the suite's own workers load it, and a job held for
    that waited out its test's bound (10 s, 15 s) or failed it. How the queue reads Host's strain is tested on a played host
    (test_queue_host.py, which holds the real `queue_pressure`)."""
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(build, "queue_pressure", lambda machine: Pressure)
        yield


@pytest.fixture(autouse=True, scope="session")
def _a_temporary_folder_of_its_own(tmp_path_factory):
    """The launcher of the work is written in the machine's temporary folder (`<tmp>/debussy-<uid>-<port>`): the suite's own, so that
    a test never writes beside the launcher of a gateway that runs."""
    import tempfile

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(tempfile, "tempdir", str(tmp_path_factory.mktemp("tmp")))
        yield


@pytest.fixture(autouse=True, scope="session")
def _no_session_declared():
    """The suite is declared by no session: the one that runs it (an agent's `debussy test`) carries its own DEBUSSY_SESSION_ID, and a
    session the ledger of a test does not know is refused (`caller_of`, card 221), where it used to be taken for the Director."""
    with pytest.MonkeyPatch.context() as patch:
        for name in ("DEBUSSY_SESSION_ID", "DEBUSSY_RUN_ID"):
            patch.delenv(name, raising=False)
        yield


@pytest.fixture(autouse=True, scope="session")
def _a_queue_read_often():
    """A queue's `wait` reads its job again every 20 ms, not every half second: a job of the suite ends in a few milliseconds, and each
    `wait` on one (`debussy run`, the real executor's tests) slept out the rest of the half second."""
    with pytest.MonkeyPatch.context() as patch:
        patch.setitem(cast(dict[str, Any], Queue.__init__.__kwdefaults__), "poll", 0.02)
        yield


REPLAYED = Ledger._migrate
MIGRATED: list[bytes] = []  # a `:memory:` ledger at the last version, as bytes, migrated once for the suite


def migrated_image() -> bytes:
    """A ledger at the last version, as bytes: every migration replayed once for the suite (a worker), on a ledger of its own."""
    if not MIGRATED:
        ledger = Ledger(":memory:", ())  # held while it is read: a ledger let go closes its connection
        ledger._migrations = MIGRATIONS
        REPLAYED(ledger, False)
        MIGRATED.append(ledger._writer.serialize())
    return MIGRATED[0]


def _copied(self: Ledger, asked: bool) -> None:
    """A new ledger at `MIGRATIONS`, in memory or in a file, is given a copy of the suite's (`migrated_image`): replaying the 82
    migrations, for each of the 2600 new ledgers the suite opens (fixtures, `build`, `debussy start`), was its largest cost in SQLite.
    A ledger already at a version, or opened with migrations of a test's own, replays them: what migrating does is pinned there."""
    if self._migrations is not MIGRATIONS or self.version:
        return REPLAYED(self, asked)
    self.migrated_from = 0
    if self.path == ":memory:":
        self._writer.deserialize(migrated_image())
        return
    image = sqlite3.connect(":memory:")
    try:
        image.deserialize(migrated_image())
        image.backup(self._writer)  # written through the file's connection: another process opening the file reads it
    finally:
        image.close()


@pytest.fixture(autouse=True)
def _ledger_rules():
    """Every test keeps the rules of the ledger's lock: a breach it made fails it."""
    FAULTS.clear()
    yield
    breaches, FAULTS[:] = list(FAULTS), []
    assert not breaches, "\n".join(dict.fromkeys(breaches))


@pytest.fixture
def handed():
    """`with handed(ledger) as rows`: every row the ledger hands over meanwhile, to whoever reads it. What a read costs beside its number
    of statements (`Ledger.metered`): a card read whole for its number, a journal nobody asked for."""

    @contextlib.contextmanager
    def watched(ledger: Ledger) -> Iterator[list[sqlite3.Row]]:
        connection, rows = ledger.db.commit.__self__, []  # type: ignore[attr-defined]  # the connection itself, under what the suite wraps it in
        before = connection.row_factory

        def kept(cursor: sqlite3.Cursor, values: tuple[Any, ...]) -> sqlite3.Row:
            rows.append(sqlite3.Row(cursor, values))
            return rows[-1]

        connection.row_factory = kept
        try:
            yield rows
        finally:
            connection.row_factory = before

    return watched


class FakeMistral:
    """Mistral's billing API, played on `127.0.0.1` (a free port), one server for the worker: `billing/budget` and `billing/subscription`
    answer what a test set (`serve`), after `delay` seconds, and every body carries the `Authorization` header it was asked with (`echo`):
    a key that leaks into a result would be found. `calls` lists what was asked, `(path, authorization)`. No test reaches the real
    Mistral: `DEBUSSY_MISTRAL_API` of every World is this server (card 286, ADR 0020 D12)."""

    def __init__(self) -> None:
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                path = self.path.split("?")[0].removeprefix("/v1/")
                auth = self.headers.get("Authorization", "")
                fake.calls.append((path, auth))
                time.sleep(fake.delay)
                status, body = fake.answers.get(path, (404, {"detail": "not found"}))
                raw = body if isinstance(body, str) else json.dumps({**body, "echo": auth})
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(raw.encode())

            def log_message(self, *args: object) -> None:
                return None

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.server.daemon_threads = True
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}/v1"
        self.reset()

    def reset(self) -> None:
        self.answers: dict[str, tuple[int, Any]] = {}
        self.calls: list[tuple[str, str]] = []
        self.delay = 0.0

    def serve(self, path: str, body: Any, status: int = 200) -> None:
        """What `billing/<path>` answers: a JSON object (the key echoed in it), or a text sent as it is."""
        self.answers[path] = (status, body)


_MISTRAL: list[FakeMistral] = []


def fake_mistral() -> FakeMistral:
    if not _MISTRAL:
        _MISTRAL.append(FakeMistral())
    return _MISTRAL[0]


@pytest.fixture(autouse=True)
def _mistral_is_played():
    """Each test finds the played Mistral empty (it answers 404 to everything): the real one is never asked."""
    if _MISTRAL:
        _MISTRAL[0].reset()


UPSTREAM = "https://example.org/debussy.git"
# The first line of a stand-in written in Python for a CLI: `-IS`, no `site` nor its paths, half the CPU of a bare start; it has the
# standard library, which is all it needs.
SHEBANG = f"#!{sys.executable} -IS\n"
FAKE_VIBE = Path(__file__).resolve().parent / "domain" / "tests" / "fake-vibe-account.py"
FAKE_CLAUDE = Path(__file__).resolve().parent / "domain" / "tests" / "fake-claude-auth.py"
# What `python3 -ISc` is given to be a server that lets in whoever connects, all that a card's server is asked by the tests: no file, whose path
# could pass the 120 characters of a board's command, and the C module, for `socket` imports enum and selectors.
ANSWERS = "import _socket, signal; s = _socket.socket(); s.bind(('127.0.0.1', {port})); s.listen(); signal.pause()"
LOGGED_IN = {
    "loggedIn": True,
    "authMethod": "claude.ai",
    "apiProvider": "firstParty",
    "email": "jean.dupont@example.org",
    "orgId": "0000-secret",
    "orgName": "Atelier Dupont",
    "subscriptionType": "max",
    "configDirectory": "/home/jean/.claude",
}


class Later:
    """What `make` builds, built at the first read of one of its attributes: a brick of the World that most tests never ask for."""

    def __init__(self, make: Callable[[], Any]):
        self._make = make

    def __getattr__(self, name: str) -> Any:
        return getattr(self._make(), name)


BOARDS = {
    "build": """[board]
name = "Travail"

[[types]]
id = "work"
handler = "card-handler"

[[states]]
id = "build"

[[states]]
id = "done"
end = "success"
""",
    "idea": """[board]
name = "Produit"

[[types]]
id = "idea"
label = "Idée"
handler = "card-handler"

[[states]]
id = "framing"

[[states]]
id = "done"
end = "success"

[[states]]
id = "closed"
end = "failure"
""",
    "parent": """[board]
name = "Produit"

[[types]]
id = "idea"
label = "Idée"
handler = "card-handler"

[[states]]
id = "framing"

[[states]]
id = "done"
end = "success"
when = { children = "ended" }

[[states]]
id = "closed"
end = "failure"
""",
    "bare": """[board]
name = "Auto"

[[types]]
id = "work"
handler = "card-handler"

[[states]]
id = "framing"
""",
    "work": """[board]
name = "Auto"

[[types]]
id = "work"
handler = "card-handler"

[[states]]
id = "framing"

[[states]]
id = "done"
end = "success"
""",
    "two": """[board]
name = "Deux"
steward = "ravel"

[[states]]
id = "todo"

[[states]]
id = "done"
from = ["todo"]
""",
}


@functools.cache
def agents_named(text: str) -> tuple[str, ...]:
    """The agents a board's text names, in its order, read once for the tests that define the same board; none when it does not read (its
    adoption says so)."""
    try:
        return tuple(dict.fromkeys(id for _, id in grammar.named(grammar.parse(text))))
    except DomainError:
        return ()


def _one_commit(at: Path) -> None:
    git(at, "init", "-q"), git(at, "commit", "-q", "--allow-empty", "-m", "un")


class World:
    """The bricks on one `:memory:` ledger and a FakeAgent, with a clock and ids a test can read: `world.sessions`, `world.assignments`, `world.boards` (their
    files in `world.folder`, the instance's `boards/`), `world.cards`, `world.host` (the machine it reads is `world.machine`), and `world.debussy` for the CLI and the gateway (`world.debussy_for(settings)` for an instance; `published` and `upstream_down` play
    Debussy's repository; the instance's Product is acme/produit, and `world.clone` plays the agent that clones a board's repository from `world.remotes`; `world.accounts` asks a played Claude Code, whose account
    `world.claude(...)` sets; GitHub is played too: `world.on_github[repo]` the issues it gives for any group of `repo`, `world.github_asked`
    what it was asked, `world.github_down` why it refuses; `world.on_pulls[url]` the state of the pull request at `url`, none for the others, `world.pulls_read` the addresses it was asked of; `world.fresh_asked` the issues' repositories and the pull requests' addresses it was asked anew, `fresh`). `world.store` is the brick's store, only for what `Sessions.trail` cannot show
    (a line on no session) or a raw read of the ledger; `world.ledger` the one ledger."""

    def sweep(self):
        """Card's pass then Board's, without the other steps (C6 is proved by `world.debussy.sweep()`, the engine's own order)."""
        released = self.cards.sweep()
        self.boards.sweep()
        return released

    def __init__(self, cap=4, folder=None, ledger_at=None, remote=False, product="acme/produit", draft=None):
        self.draft = draft
        self.ledger = ledger = open_ledger(ledger_at or ":memory:")
        self.agent = FakeAgent()
        for verb in ("launch", "send", "observe", "skills", "kill"):
            setattr(self.agent, verb, outside(ledger, f"the runner's {verb}", getattr(self.agent, verb)))
        self.paused = False
        self.at = ""
        self.quota = "ok"
        self.held = ""  # what the quota's pace holds back at the Hub, when a test says it without an account
        ids, ticks = itertools.count(1), itertools.count(0)

        def clock():
            if self.at:
                return self.at
            t = next(ticks)
            return f"2026-11-08T{10 + t // 3600:02d}:{t // 60 % 60:02d}:{t % 60:02d}Z"

        if folder is None:
            atexit.register(shutil.rmtree, made := tempfile.mkdtemp(prefix="debussy-world-"), True)
            folder = Path(made) / "boards"
        self.folder, home = folder, folder.parent
        state = home / "runtime"
        self.runners = Runners(ledger, state / "runners", clock=clock)
        self.sessions = Sessions(
            ledger,
            Harnesses([self.agent], remote=Remote(self.runners, {"claude": READER}))
            if remote  # a session at a runner writes its orders, taken by hand; else the fake agent runs it as it would at the Hub
            else self.agent,
            runners=self.runners,
            terms=lambda owner, role: self.terms_of(owner, role),
            labels=lambda owners: self.assignments.chains.labels(owners),
            directors=lambda: {f"director:{x.login}": x.name for x in self.logins},
            media=state / "media" / "sessions",
            roots={"runtime": state},
            cap=cap,
            paused=lambda: self.paused,
            pace=lambda runner: (self.held or (self._made[-1].holds() if self._made else "")) if runner == "" else "",
            clock=clock,
            new_id=lambda: f"id-{next(ids):04d}",
        )
        labels = {**FUNCTIONS, **instance.FUNCTIONS}
        self.registry = FixtureIds(
            ledger, home / "agents"
        )  # the registry of emitted ids; a fixture's board is adopted by it (`define`), never emitted
        self.library = Upstream(
            home / FILE,
            state / "skills",
            draft=self.draft,
            names=lambda ids: self.assignments.agent_names(ids),
            files=lambda: self.assignments.installs(),
            holders=lambda: inverted(self.assignments.installs()),
            called=lambda: {fonds.bare(c.name) for c in self.sessions.skill_calls()},
        )  # the fonds, shared with Assignments (`world.library.avatars`, `world.library.personas`); the ports are those `build.py` gives
        self.assignments = Assignments(
            ledger,
            self.sessions,
            agents=home / "agents",
            upstream=self.library,
            ids=self.registry,
            labels=labels,
            posts=lambda: self.boards.posts(),
            recruits=lambda: self.boards.recruited(),
            works=lambda id: self.cards.works(id),
            reads=("Bash(read *)",),  # made-up: the real ones are the module Git's, handed by build.py
            places=lambda owners: {
                **self.boards.named(owners),
                **named_stages(self.boards, owners),
                **self.plans.named(owners),
                **{o: k.title for o, k in self.cards.known(owners).items()},
            },
            team=lambda owner: self.team(owner),
            members=lambda owner: self.members(owner),
            guidance=lambda root, agent: self.boards.guidance(root.partition(":")[2], agent) if root.startswith("board:") else "",
            threads=THREADS,
            paused=lambda owner: self.aside(owner),
            clock=clock,
            draft=self.draft,
        )
        self.documents = Documents(
            home,
            state,
            lambda id: self.assignments.kept(id),
            clock=clock,
            draft=self.draft,
        )
        self.terms_of: Callable[[str, str], Any] = lambda owner, role: self.assignments.terms(owner, role)
        self.aside: Callable[[str], bool] = lambda owner: any(k.aside for k in self.cards.known([owner]).values())
        self.team: Callable[[str], Any] = lambda owner: None
        self.members: Callable[[str], Any] = lambda owner: None
        self.instance_subjects: list[str] = []
        self.remotes = home / "remotes"
        self.logins: list[director.Login] = []
        self.on_github: dict[str, list[Issue]] = {}
        self.github_asked: list[tuple[str, str, str, str]] = []
        self.github_down = ""
        self.groups: tuple[tuple[str, tuple[str, ...]], ...] = ()
        self.first: list[str] = []
        self.archive: Archive | None = None
        self.on_pulls: dict[str, Pull] = {}
        self.pull_labels: dict[str, tuple[str, ...]] = {}
        self.atelier: dict[str, str] = {}
        self.copy_of: dict[str, Path] = {}
        self.merges: dict[str, dict[int, str]] = {}
        self.pull_lists: list[tuple[str, tuple[str, ...], str]] = []
        self.pulls_read: list[str] = []
        self.fresh_asked: list[str] = []
        files = BoardFiles(self.folder)
        for verb in ("read", "write", "ids", "delete"):
            setattr(files, verb, outside(ledger, f"the boards' files ({verb})", getattr(files, verb)))
        levels = ("neutral", "ok", "warn", "bad")
        self.boards = Boards(
            ledger,
            self.assignments,
            files,
            cwd=str(home),
            instance="Test",
            product=product,
            archive=lambda: self.archive,
            clones_at=state / "clones",
            folders_at=state / "boards",
            groups=lambda: self.groups,
            first=outside(ledger, "the instance's artifacts list", lambda: self.first, noted=False),
            bound=outside(ledger, "the instance's bound of its routines", lambda: routines_live(home), noted=False),
            cards=lambda: self.cards,
            paused=lambda: self.paused,
            quota=lambda worst: levels.index(self.quota) <= levels.index(worst),
            clock=clock,
            stamp=outside(ledger, "the instance's files (stamp)", lambda: stat_stamp(folders=[self.folder, home / "agents"])),
            ids=self.registry,
            draft=self.draft,
            history=outside(ledger, "the boards' history", git_history),
        )
        self.confining = confined  # the rule Card is handed for the threads that write on a card's lot and message alone
        self.media = state / "media" / "cards"
        self.cards: Cards = Cards(
            ledger,
            self.sessions,
            self.assignments,
            self.boards,
            cycle_for=lambda board: self.boards.cycles(board),
            post_of=post_of,
            confined=lambda thread: self.confining(thread),
            media=self.media,
            clock=clock,
            wake=lambda board, state: waking(self.boards, lambda text, caller: self.instance_subjects.append(text), board, state),
            jobs=outside(ledger, "the queue's jobs", lambda: card_jobs(self.queue)(), noted=False),
            history=outside(ledger, "the queue's history", lambda owners: card_history(self.queue)(owners), noted=False),
            gh=Played(ledger, self),
            copies=state / "copies",
            where=lambda key: self.atelier.get(key, ""),
            runners=self.runners,
            copy_url=lambda name: f"file://{self.copy_of.get(name, home / 'absent')}",
            mark=outside(ledger, "the mark", lambda: marking(ledger.mark, self.instance.stamp)(), noted=False),
        )
        self.journal = Journal(ledger, readers=(self.cards.reader(), self.boards.reader()), clock=clock)
        self.machine = Reading(at="", cores=4, load=1.0)
        self.host = Host(ledger, outside(ledger, "the machine", lambda at: dataclasses.replace(self.machine, at=at)), clock=clock)
        self.plans = Plan(
            ledger,
            clock=clock,
            file=home / "plans" / "plan.toml",
            boards=self.boards,
            cards=self.cards,
            agents=self.assignments,
            directors=lambda: self.logins,
            runners=self.runners,
        )
        self.executor = FakeExecutor()
        for verb in (
            "start",
            "alive",
            "ending",
            "output",
            "stop",
        ):
            setattr(self.executor, verb, outside(ledger, f"the queue's {verb}", getattr(self.executor, verb)))
        self.pressure = Pressure()
        self.queue: Queue = Queue(
            ledger,
            self.executor,
            paused=lambda: self.paused,
            pressure=lambda: self.pressure,
            clock=clock,
            sleep=lambda s: None,
            ram=16 << 30,
        )
        self.published: list[str] = []
        self.upstream_down = False
        self.start_alive = True
        self.running = "0.0.0"
        self.clock = clock
        bare = Settings(home=None, runtime=state)
        self.instance: instance.Keeper = self.keeper(bare)
        self.ledger = ledger
        self._made: list[account.Accounts] = []
        self._played: account.Accounts | None = None
        self._claude_state: Path | None = None
        self.debussy = Debussy(
            library=self.library,
            documents=self.documents,
            sessions=self.sessions,
            assignments=self.assignments,
            boards=self.boards,
            cards=self.cards,
            plans=self.plans,
            journal=self.journal,
            host=self.host,
            queue=self.queue,
            instance=self.instance,
            runtime=self.runtime_for(bare),
            runners=Runners(ledger, state / "runners"),
            account=cast(account.Accounts, Later(lambda: self.accounts)),
            settings=bare,
            mark=marking(ledger.mark, self.instance.stamp),  # as `build.py` hands it: the instance's files with the ledger
            ledger_mark=ledger.mark,
            metered=ledger.metered,
            reading=ledger.reading,
            extensions=Extensions(),
        )

    @property
    def accounts(self):
        """The account module on the played Claude Code of the test's folder (`_accounts`), made at its first use: the played Claude Code
        is a folder and two files, which most tests never ask for."""
        if self._played is None:
            self._played = self._accounts(self.folder.parent / "claude")
        return self._played

    def _accounts(self, at, clock=None, *, added=True, ledger=None):
        """The account module on a played Claude Code (FAKE_CLAUDE), its state in `at/state.json`, logged in as LOGGED_IN unless a state
        is there already: a test's own brick on the test's folder, made before `accounts`, keeps the state the test gave it. A provider
        is added to it, both, unless `added` is false (an instance that has chosen none, card 463); `ledger`: another than the World's."""
        at.mkdir(parents=True, exist_ok=True)
        self._claude_state = at / "state.json"
        if not self._claude_state.exists():
            self._claude_state.write_text(json.dumps({"account": LOGGED_IN, "next": LOGGED_IN}))
        claude = at / "claude"
        claude.write_text(f'#!/bin/sh\nexec "{sys.executable}" -IS "{FAKE_CLAUDE}" "{self._claude_state}" "$@"\n')
        claude.chmod(0o755)
        self._vibe_state = at / "vibe-state.json"
        if not self._vibe_state.exists():
            self._vibe_state.write_text(json.dumps({"good": ["sk-good-1234abcd"]}))
        vibe = at / "vibe"
        vibe.write_text(f'#!/bin/sh\nexec "{sys.executable}" -IS "{FAKE_VIBE}" "{self._vibe_state}" "$@"\n')
        vibe.chmod(0o755)
        self.vibe_exe = vibe
        self.machine_home = at / "machine-home"  # this machine's HOME, where `found` looks for a Vibe key (`.vibe/.env`)
        settings = Settings(
            home=None,
            runtime=at,
            env={
                "DEBUSSY_CLAUDE": str(claude),
                "DEBUSSY_VIBE": str(vibe),
                "DEBUSSY_MISTRAL_API": fake_mistral().url,
                "HOME": str(self.machine_home),
            },
        )
        self.vibe_dir = settings.vibe_dir
        quiet = [added]  # the providers are added with the clock still: a test's clock counts its reads (the probe's stamps)
        base = clock or self.clock
        made = account.wire(
            ledger or self.ledger,
            settings,
            self.sessions,
            clock=lambda: "2026-11-08T10:00:00Z" if quiet[0] else base(),
            server=self.assignments.connectors.server,
            env_local=self.folder.parent / ".env.local",
        )
        if added:
            for harness in ("claude", "vibe"):
                made.add(harness)
        quiet[0] = False
        self._made.append(made)
        return made

    def with_servers(self, root: Path) -> Worksites:
        """The cards given a worksite at `root` where servers are launched, in a PATH-only environment, a short grace: its calls watched
        like every adapter (never with the ledger's lock held). The servers still running are stopped when the World closes."""
        sites = Worksites(root, env=lambda: {"PATH": os.environ["PATH"]}, grace=0.2, merges=self._merges, where=self.cards._workplace.at)
        for verb in ("open", "serve", "server", "stop", "servers", "sweep", "releases"):
            setattr(sites, verb, outside(self.ledger, f"a worksite's {verb}", getattr(sites, verb)))
        self._work_in(sites, but=("_pass",))  # the pass starts a handler where the cards were wired to
        self._sites = (sites, root)
        return sites

    def with_benches(self, root: Path | None, benches: Path) -> Worksites:
        """The cards given a worksite at `root` (None: none) whose benches are at `benches`,         servers, the handler's start): to be called before a card is made, since its handler is born with it (card 296)."""
        sites = Worksites(root, benches=benches, merges=self._merges, pulls=self._pull)
        self._work_in(sites)
        return sites

    def _work_in(self, sites: Worksites, but: Container[str] = ()) -> None:
        """`sites` in the place of the worksites the cards were wired with: in `Cards`, and in each object it holds that keeps them, but
        those it holds under a name of `but`."""
        for part in (self.cards, *(x for name, x in vars(self.cards).items() if name not in but)):
            if "_worksite" in getattr(part, "__dict__", {}):
                part._worksite = sites

    def close(self) -> None:
        """A login a test left under way stopped: its `claude auth login`, a process, would wait for its code until the worker ends."""
        if found := getattr(self, "_sites", None):
            sites, root = found
            for folder in root.glob("*/serve"):
                sites.stop(folder.parent.name)
        for made in self._made:
            with made._logins:
                for harness in list(made._pending):
                    made._drop(harness)

    def claude(self, **state):
        """The played Claude Code's state, changed: `account` (what `auth status` says), `next` (who `auth login` logs in), and the
        keys that break it (`broken`, `no_url`, `by_itself`, `logout_fails`), and what the probe reports (`quota`, `probe_fails`; see
        fake-claude-auth.py)."""
        file = self._state()
        file.write_text(json.dumps({**json.loads(file.read_text()), **state}))

    def vibe(self, **state):
        """The played Mistral Vibe's state, changed: `good` (the keys its `-p` accepts), `echo_key`, `slow` (see fake-vibe-account.py)."""
        _ = self.accounts
        self._vibe_state.write_text(json.dumps({**json.loads(self._vibe_state.read_text()), **state}))

    @property
    def mistral(self) -> FakeMistral:
        """The played Mistral billing API (`FakeMistral`), the one every World's Vibe asks."""
        return fake_mistral()

    def vibe_said(self):
        _ = self.accounts
        return json.loads(self._vibe_state.read_text())

    def claude_said(self):
        return json.loads(self._state().read_text())

    def _state(self) -> Path:
        """The played Claude Code's state file: the last made (`_accounts`), else that of `accounts`, made for it."""
        if self._claude_state is None:
            _ = self.accounts
        assert self._claude_state is not None
        return self._claude_state

    def _issues(self, repository, state, assignee="", milestone="", fresh=False, labels=()):
        if self.github_down:
            raise refused("GITHUB", self.github_down)
        self.github_asked.append((repository, state, assignee, milestone))
        if fresh:
            self.fresh_asked.append(repository)
        return tuple(i for i in self.on_github.get(repository, []) if set(labels) <= set(i.labels))

    def _pull(self, url, fresh=False):
        self.pulls_read.append(url)
        if fresh:
            self.fresh_asked.append(url)
        if self.github_down:
            raise refused("GITHUB", self.github_down)
        return self.on_pulls.get(url)

    def _pulls(self, repository, labels, assignee, fresh=False):
        """`gh pr list`: the pull requests of `repository` (as `owner/name`, any case) that carry all `labels`, in the order they were set. It
        filters no state: a closed one it says anyway is what `Cards` must not list."""
        if self.github_down:
            raise refused("GITHUB", self.github_down)
        self.pull_lists.append((repository, tuple(labels), assignee))
        if fresh:
            self.fresh_asked.append(repository)
        return tuple(
            p
            for url, p in self.on_pulls.items()
            if (found := pulled_at(url)) and found[0] == repository.casefold() and set(labels) <= set(self.pull_labels.get(url, ()))
        )

    def _merges(self, repository, fresh=False):
        if self.github_down:
            raise refused("GITHUB", self.github_down)
        return dict(self.merges.get(repository, {}))

    def keeper(self, settings, extensions=lambda: (), upstream=None):
        """The instance's module on these sessions, for `settings`, Debussy's repository the fake upstream (`published`)."""
        s = dataclasses.replace(settings, env={**settings.env, "DEBUSSY_UPSTREAM": UPSTREAM})
        return instance.wire(
            s,
            self.sessions,
            self.assignments,
            self.runtime_for(s),
            mark=self.ledger.mark,
            boards=self.boards,
            queue_held=lambda: self.queue.held(),
            closed=lambda: self._made[-1].quota().closed if self._made else None,
            quota_queued=lambda: self.cards.quota_queued(),
            extensions=extensions,
            upstream=upstream or self.library,
            draft=self.draft,
            clock=lambda: self.clock(),
        )

    def fonds(self, runtime, fetch=None):
        """The world's fonds kept in `runtime` (its copies and downloads under `library/`), every source it plugs played by `fetch(url, here)`:
        what a test says of the libraries it plugs. Returns the catalogue of the skills."""
        self.library.home = runtime / "library"
        if fetch is not None:
            self.library.fetch = fetch
        return self.library.skills

    def play_templates(self, *where, upstream=None, **given):
        """The templates of agents read from now on the folders and the sources a test plays (`Templates`), and the fonds from `upstream` when
        it is given: by the service and by the files of the brick it handed them to."""
        a = self.assignments
        a._templates = a._declarations._templates = Templates(*where, upstream=upstream, **given)
        if upstream is not None:
            a._upstream = a._declarations._upstream = a._harnesses._upstream = upstream
            a.trace._upstream = a._edits._upstream = a._pages._upstream = upstream

    def runtime_for(self, settings):
        """The runtime on the world's ledger, for `settings`, Debussy's repository the fake upstream (`published`)."""
        s = dataclasses.replace(settings, env={**settings.env, "DEBUSSY_UPSTREAM": UPSTREAM})
        return runtime.wire(
            self.ledger,
            s,
            tags=outside(self.ledger, "Debussy's repository", self._tags, network=True),
            clock=self.clock,
            running=self.running,
            alive=lambda pid: self.start_alive,
        )

    def _tags(self, url):
        if self.upstream_down:
            raise not_found("UPSTREAM", f"{url}: unreachable")
        return self.published

    def debussy_for(self, settings):
        """`Debussy` on the world's bricks, for the instance `settings` define, its extensions loaded as `build` does."""
        extensions = Extensions()
        keeper = self.keeper(settings, lambda: extensions.report)
        d = Debussy(
            sessions=self.sessions,
            assignments=self.assignments,
            library=self.library,
            documents=self.documents,
            boards=self.boards,
            cards=self.cards,
            plans=self.plans,
            journal=self.journal,
            host=self.host,
            queue=self.queue,
            instance=keeper,
            runtime=self.runtime_for(settings),
            runners=self.debussy.runners,
            account=cast(account.Accounts, Later(lambda: self.accounts)),
            settings=settings,
            mark=marking(self.ledger.mark, keeper.stamp),
            ledger_mark=self.ledger.mark,
            metered=self.ledger.metered,
            reading=self.ledger.reading,
            extensions=extensions,
        )
        extensions.load(settings.instance, d)
        return d

    def remote(self, repo):
        """A repository `repo` (owner/name) the boards' clones are made from: a git repository with one commit, in `world.remotes`."""
        return built(self.remotes / repo, _one_commit)

    def clone(self, board, repository=""):
        """What the agent that works on a board's cards does, Debussy no longer: `git clone` of one of its repositories (its id; "": the
        default one) from `world.remotes` into the folder the board says its clone is in; the clone as the board then shows it."""
        r = next(x for x in self.boards.repositories(board) if (x.id == repository if repository else x.default))
        if not Path(r.path).is_dir():
            cloned(self.remotes / r.repository, Path(r.path), _whole)
        return next(c for c in self.boards.get(board).clones if c.repository == r.id)

    def leave(self, said="", rc=0):
        """What follows a pass that asked stewards to leave: each last run is launched, ends saying `said` (nothing: the relief takes the
        end of the run before), and the pass runs again."""
        self.sessions.sweep()
        for s in self.sessions.find(archived=False):
            if s.leaving == "asked":
                self.agent.finish(self.sessions.get(s.id).runs[-1].id, result=said, rc=rc)
        self.sessions.sweep()
        self.debussy.sweep()

    def define(self, id, text):
        """The board `id` defined by `text`, as its Board Steward would: its file written in the instance's folder, then the pass."""
        self.registry.adopt([id], "board")  # a fixture's id is readable (`ravel`), so the registry adopts it: nothing emitted it
        self.written(id, text)

    def written(self, id, text):
        """The file of a board whose id was emitted (`boards.create`), as its Board Steward writes it: at that id, then the pass. Its id is the
        registry's already, so it is not adopted. The board is there, or it fails here; a test that reads it asks `boards.get`, few do."""
        self.folder.mkdir(parents=True, exist_ok=True)
        (self.folder / f"{id}.toml").write_text(text)
        self.declare_agents(text)
        self.boards.sync()
        self.boards.cycles(id)

    def post_of(self, board=None):
        """The id of the board of post that holds the requests of `board`'s Board Steward (None: the Instance Steward's): emitted, so found by its `for`."""
        to = ("steward", board) if board else ("instance", "")
        [found] = [b.id for b in self.boards.list().boards if self.boards.addressee(b.id) == to]
        return found

    def declare_agents(self, text):
        """An empty file for each agent the posts of `text` name that the instance does not declare yet (a post takes declared agents)."""
        declared, agents = set(self.assignments.declared()), self.folder.parent / "agents"
        if missing := [id for id in agents_named(text) if id not in declared]:
            agents.mkdir(parents=True, exist_ok=True)
            for id in missing:
                (agents / f"{id}.toml").write_text("")
            self.registry.adopt(missing, "agent")  # a fixture's agent is readable (`lead`): the registry adopts it, nothing emitted it

    def outdate(self, id, text):
        """The board `id` left on `text`, its file and its active definition, as one adopted under a grammar Debussy no longer reads
        (the pass adopts only what reads: the ledger is written by hand)."""
        (self.folder / f"{id}.toml").write_text(text)
        self.ledger.db.execute("UPDATE boards SET definition=? WHERE id=?", (text, id))

    def add_board(self, id, *states, name=""):
        """A board whose states are `states`, in order, free to enter from anywhere, and one card type (`card`) through them all: the
        first is where its cards are born."""
        text = f'[board]\nname = "{name or id}"\n' + "".join(f'[[states]]\nid = "{s}"\n' for s in states)
        self.define(id, text + '[[types]]\nid = "card"\nlabel = "Carte"\n')

    def board(self, kind, id=None, *, keys="", extra=""):
        """The catalogue's board `kind` (`BOARDS`), defined as `id` (`kind` by default). `keys` are lines added to its `[board]` table and `extra`
        tables added at its end: the caller never has to know that a table's keys come before any other table."""
        text = BOARDS[kind]
        cut = text.index("[[")
        keys = keys + "\n" if keys and not keys.endswith("\n") else keys
        self.define(id or kind, text[:cut] + keys + text[cut:] + extra)

    @property
    def store(self):
        return self.sessions._store

    def lock_free(self):
        """Whether another thread may take the ledger's lock now: False while the calling thread holds it."""
        lock, got = self.store._ledger.lock, []

        def probe():
            if ok := lock.acquire(blocking=False):
                lock.release()
            got.append(ok)

        other = threading.Thread(target=probe)
        other.start()
        other.join()
        return got[0]


@pytest.fixture
def ask():
    """A builder of a questionnaire's `[[questions]]` table, with a `context` by default (a deposit refuses a question without one, card
    61): `context=None` leaves it out, for the tests of the refusal; `extra` is TOML lines added to the table."""

    def build(id="a", text="t", context="Ce qui est demandé, et ce qu'engage chaque option.", extra=""):
        head = f"[[questions]]\nid = '{id}'\ntext = {text!r}\n"
        ctx = "" if context is None else f"context = {context!r}\n"
        return head + ctx + "options = [{id='x',label='X'},{id='y',label='Y'}]\n" + extra

    return build


def world_in(home: Path) -> World:
    """A World in the folder `home`, on `:memory:`; on a ledger in a file when `DEBUSSY_TEST_LEDGER=file`, where a GET reads apart (the
    suite runs both ways, ADR 0095). `DEBUSSY_TEST_CENSUS=<file>` also lists there what a read apart did that a read does not (`CENSUS`)."""
    at = home / "runtime" / "debussy.sqlite" if os.environ.get("DEBUSSY_TEST_LEDGER") == "file" else None
    return World(folder=home / "boards", ledger_at=at)


@pytest.fixture
def world(tmp_path):
    w = world_in(tmp_path)
    yield w
    w.close()


@pytest.fixture
def file_world(tmp_path):
    """The same World on a ledger in a file, where `reading()` reads apart (in `:memory:` it does nothing)."""
    w = World(folder=tmp_path / "boards", ledger_at=tmp_path / "runtime" / "debussy.sqlite")
    yield w
    w.close()


class LocalLibrary:
    """A Git repository that plays a library of skills: skills written in it and committed (a source a test plugs, `world.fonds`)."""

    def __init__(self, root: Path):
        self.root = root
        root.mkdir(parents=True)

    def skill(self, name: str, description: str = "", folder: str | None = None, body: str = "") -> None:
        where = self.root / (folder or name)
        where.mkdir(parents=True, exist_ok=True)
        (where / "SKILL.md").write_text(
            f"---\nname: {name}\ndescription: {description or name + ' skill'}\n---\n{body or 'Body of ' + name}\n"
        )

    def commit(self, message: str = "skills") -> str:
        return committed(self.root, message)

    def fetch(self, url: str, here: Path) -> None:
        """Whatever the address says, a copy of this library: what a test gives in place of the network."""
        cloned(self.root, here)


_TIMES = itertools.count(1)


def stamped(path: Path) -> None:
    """Gives `path`, a file or a folder just written, a time of its own: two writes in one tick of the file system have the same."""
    os.utime(path, (0, next(_TIMES)))


def write_persona(root: Path, word: str, text: str) -> None:
    """The persona's file `personas/<word>.toml` of the instance at `root`."""
    (root / "personas").mkdir(exist_ok=True)
    file = root / "personas" / f"{word}.toml"
    born = not file.exists()
    file.write_text(text)
    stamped(file)
    if born:  # a file written again leaves its folder as it was
        stamped(root / "personas")


def write_agent(folder: Path, id: str, text: str = "", persona: str | None = None) -> None:
    """The agent's file `folder/<id>.toml`; with `persona` (the lines of its file), `personas/<id>.toml` beside `folder`, and the agent's
    line of `cast.toml` that says the persona plays it (ADR 0096). Without `persona`, who plays it is left as it was."""
    folder.mkdir(parents=True, exist_ok=True)
    (folder / f"{id}.toml").write_text(text)
    if persona is None:
        return
    root = folder.parent
    write_persona(root, id, persona)
    cast = root / "cast.toml"
    lines = [x for x in (cast.read_text().splitlines(True) if cast.exists() else []) if not x.startswith(f'{id} = "')]
    cast.write_text("".join(lines) + f'{id} = "{id}"\n')


TOML = '[instance]\nid = "demo"\nname = "Démo"\nversion = "0.1.0"\nproduct = "acme/produit"\n'
BOARD = '[board]\nname = "{name}"\n[[states]]\nid = "todo"\n[[types]]\nid = "card"\nlabel = "Carte"\n'
PYPROJECT = 'debussy-cli = {{ git = "https://x/d.git", tag = "v{pin}" }}\n'


def _world_of(root: Path, draft: Any = None) -> World:
    """The world of the instance at `root`, its board `x` adopted and its first pass made."""
    world = World(folder=root / "boards", draft=draft)
    world.registry.adopt(["x"], "board")
    world.boards.sync()
    return world


def _an_instance(at: Path, pin: str) -> None:
    """The remote and the root of an `InstanceRepo`, once the instance's first pass has written the boards of its posts."""
    remote, root = at / "remote.git", at / "root"
    git(at, "init", "-q", "--bare", "-b", "main", str(remote))
    landed(remote, {"debussy.toml": TOML, "pyproject.toml": PYPROJECT.format(pin=pin), "boards/x.toml": BOARD.format(name="Un")}, "one")
    git(at, "clone", "-q", str(remote), str(root))
    (root / ".git" / "info").mkdir(exist_ok=True)
    # The world's bricks keep their locks there; a real instance has its runtime elsewhere.
    (root / ".git" / "info" / "exclude").write_text("runtime/\n")
    _world_of(root).close()
    git(root, "add", "--all", "boards")
    git(root, "commit", "-qm", "posts", "--allow-empty")
    git(root, "push", "-q", "origin", "HEAD:main")


class InstanceRepo:
    """An instance that is a repository of its own (card 331): `remote` a bare repository with `main`, `root` a clone of it (the instance's
    folder: `debussy.toml`, `pyproject.toml`, `boards/x.toml`, the boards of its posts), and `land`, what lands on the remote from elsewhere.
    `world` runs on the root's `boards/`, and its board `x` is adopted."""

    def __init__(self, tmp_path: Path, pin: str = "0.0.1", drafted: bool = False):
        self.remote, self.root, self.state = tmp_path / "remote.git", tmp_path / "root", tmp_path / "state"
        self.draft, self.drafting = self.state / "draft", None
        built(tmp_path, _an_instance, pin)
        if drafted:  # the remote refuses a direct push to `main` (a ruleset); the draft is armed on the root
            hook = self.remote / "hooks" / "pre-receive"
            hook.parent.mkdir(exist_ok=True)
            hook.write_text(
                '#!/bin/sh\nwhile read old new ref; do\n  [ "$ref" = refs/heads/main ] && [ -z "$FAKE_GH_MERGE" ]'
                ' && { echo "direct push refused" >&2; exit 1; }\ndone\nexit 0\n'
            )
            hook.chmod(0o755)
            self.gh = tmp_path / "gh"
            fake = Path(__file__).parent / "domain" / "tests" / "fixtures" / "fake-gh.py"
            self.gh.write_text(f'#!/bin/sh\nexec {sys.executable} -IS {fake} {tmp_path / "gh-state"} {self.remote} "$@"\n')
            self.gh.chmod(0o755)
            self.drafting = instance.drafting(self.settings)
        self.world = _world_of(self.root, self.drafting)

    def drafted(self) -> list[str]:
        """The subjects of the commits the draft holds beyond `origin/main`, oldest first."""
        if not self.draft.is_dir():
            return []
        return git(self.draft, "log", "--reverse", "--format=%s", "origin/main..HEAD").splitlines()

    def land(self, files: dict[str, str], message: str) -> None:
        """A commit of `files` on the remote's `main`, from somewhere else."""
        landed(self.remote, files, message)

    @property
    def settings(self) -> Settings:
        env = {"DEBUSSY_GH": str(self.gh)} if hasattr(self, "gh") else {}
        return Settings(home=None, runtime=self.state, instance=read(self.root), env=env)

    def head(self) -> str:
        return git(self.root, "rev-parse", "HEAD").strip()

    def origin(self) -> str:
        return git(self.remote, "rev-parse", "main").strip()


@pytest.fixture
def drafted_repo(tmp_path):
    made = InstanceRepo(tmp_path, drafted=True)
    yield made
    made.world.close()


@pytest.fixture
def instance_repo(tmp_path):
    made = InstanceRepo(tmp_path)
    yield made
    made.world.close()


MERGE_URL = "https://github.com/acme/app/pull/18"
MERGE_OTHER = "https://github.com/acme/elsewhere/pull/3"
MERGE_BOARD = """
[board]
name = "Fusion"

[[recipes]]
id = "fusion"
label = "Fusion"
run = '''sh -c "{command}"'''

[[types]]
id = "work"
label = "Travail"
handler = "card-handler"

[[types.artifacts]]
id = "pr"
label = "La PR"
form = "link"
recipe = "fusion"

[[types.artifacts]]
id = "plain"
label = "Sans recette"
form = "link"

[[states]]
id = "framing"

[[repositories]]
id = "app"
repository = "acme/app"
default = true
"""


class MergeForge(dict[str, Pull]):
    """The pull requests GitHub knows: the merge happens (the address is read merged) once a command has touched `marker`."""

    def __init__(self, marker: Path):
        super().__init__()
        self.marker = marker

    def get(self, url, default=None):
        found = super().get(url, default)
        return Pull("merged", found.title, found.head, found.base) if found and self.marker.exists() else found


def merge_pull(**kw):
    return Pull(**{"state": "open", "title": "Reprendre le tableau", "head": "card-1", "base": "main", **kw})


def merge_deposit(world, c, type, url):
    return world.cards.deposits.deposit(c, type, caller=Caller("session", "id-0001"), url=url)[0].id


def card_to_merge(world, tmp_path, command="exit 0", type="pr", url=MERGE_URL):
    """A card with a pull request deposited, its handler at rest (nothing works on it), and the recipe `command` (`MARK` is the marker)."""
    marker = tmp_path / "benches" / "1" / "merged"
    world.with_benches(tmp_path / "sites", tmp_path / "benches")
    world.on_pulls = MergeForge(marker)
    world.on_pulls[MERGE_URL] = merge_pull()
    world.on_pulls[MERGE_OTHER] = merge_pull()
    world.define("fusion", MERGE_BOARD.replace("{command}", command.replace("MARK", "merged")))
    c = str(world.cards.create(NewCard(title="Une carte", board="fusion")).id)
    world.agent.finish(world.sessions.get("card-1").runs[-1].id)
    world.sessions.sweep()
    return c, merge_deposit(world, c, type, url)
