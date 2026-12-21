"""service: `Worksites`, where each owner works apart from every other (ADR 0083). It touches the disk and asks the module Git, the lock
of no ledger held: it has none.

    Worksites(root, pulls=)       `root`: where each owner has its folder (None: no folder is made); `pulls`: a pull request's state; `benches`: where
                                  each owner's bench is (None: none)
    open(key, repositories)       the owner's folder and a work folder per repository, made now, empty; None when none can be made
    bench(key)                    the owner's bench, `<benches>/<key>`, made now, in no repository; empty when none
    changes(key, asked)           what each head changed against its base, `(prefix, name, clone, head, base)`, read now: on the seat's copy of
                                  `name` for a key at an atelier, else on the clone (ADR 0103 D6)
    tree(root)                    what git says of a tree now (`git.tree`); None when it says nothing
    releases(clone, repository)   the first tag of the clone that holds the merge commit of each merged pull request (`Released`); None when not said
    pull(url, fresh)              the state of the pull request at `url`, as the module Git keeps it, anew if `fresh`; None when it cannot be said
    clear(key)                    the owner's folder gone, with all it holds but the work not pushed: the folders kept, by path; its bench always goes
    once(key, run, within)        a command run to its end in the key's bench, killed past `within` seconds (`Ran`)
    serve(key, name, run, at)     a server launched, in a process group of its own, at the port the OS gave; the one that lives is given back, never two,
                                  and at most `cap` live under the root (`SERVERS`)
    server(key, name)             its record read and judged now, a transition written as it is read (`Server`)
    stop(key, name, why)          the group of a server (of every server of the key, with no name) told to end, killed after the grace; off with `why`
    servers()                     the servers that live (`starting`, `up`) under the root, each judged, the oldest first, with their key
    sweep(now)                    every record judged at `now`: an `up` one past its end of life stopped, a `starting` one too slow failed, a lost one
                                  cleaned, an orphan that lives with the same start time taken again; the servers that moved, with their key

A server is a record `<root>/<key>/serve/<name>.json`, beside its `.log` and `.rc` (the code its command ended with), no table; each read,
modify and write is under a `flock` of `<root>/.serve.lock`, and a record is written by a temporary file then `replace`; a leader is acted on only when its start time (`ps`) is the one recorded, and the
addresses a server listens on (`lsof`) are looked at as it comes up, then once a minute at most (ADR 0097)."""

from __future__ import annotations

import fcntl
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import tempfile
import time
from collections.abc import Callable, Collection, Iterator, Mapping, Sequence
from contextlib import contextmanager, suppress
from dataclasses import asdict, replace
from pathlib import Path

from debussy import git
from debussy.git import Pull, Ref, Topology, Tree, WorktreeState, branch_changes
from debussy.kernel.errors import DomainError, not_found, refused
from debussy.kernel.process import runs
from debussy.runners import Runners
from debussy.worksite import model as m
from debussy.worksite.copies import Copies, github
from debussy.worksite.model import (
    SITE_CLEAR,
    SITE_DIR,
    SITE_OPEN,
    SITE_ROOT,
    TAIL_MAX,
    Changes,
    Drifted,
    Place,
    Ran,
    Record,
    Released,
    Server,
    gap,
    merged,
)

_WORD = re.compile(r"[A-Za-z0-9_.-]+")
_LEADER = [
    "/bin/sh",
    "-c",
    '"$@"; echo $? > "$0"',
]  # the command is positional words, never read by the shell; `$0` is the file of its code
_TAIL_BYTES = 64 * 1024  # how much of the end of a log is read for its last lines


class Worksites:
    def __init__(
        self,
        root: Path | None,
        pulls: Callable[[str, bool], Pull | None] = lambda url, fresh: None,
        env: Callable[[], Mapping[str, str]] = lambda: dict(os.environ),
        *,
        grace: float = m.GRACE,
        within: float = m.START_WITHIN,
        copies: Path | None = None,
        where: Callable[[str], str] = lambda key: "",
        copy_url: Callable[[str], str] | None = None,
        merges: Callable[[str, bool], Mapping[int, str]] = lambda repository, fresh: {},
        benches: Path | None = None,
        runners: Runners | None = None,
    ):
        """`env`: the environment a server is launched with (asked at each launch); `grace`, `within`: the seconds a group gets to end
        before it is killed, and a server to answer before it has failed. `copies`: where the seat keeps its copies of the repositories
        (None: none is read); `where(key)`: the atelier a key works at, empty for the seat; `copy_url(name)`: where a copy comes from (None: GitHub's). `merges(repository, fresh)`: the merge commit of each merged pull request of a repository, by number.
        `runners`: where the orders of a key at an atelier are written (`site.open`, `site.clear`)."""
        self._runners = runners
        self._merges = merges
        self._benches = benches
        self._root, self._pulls, self._env, self._grace, self._within = root, pulls, env, grace, within
        self._copies = Copies(copies, copy_url or github) if copies is not None else None
        self._where = where

    def open(self, key: str, repositories: Sequence[str]) -> Place | None:
        """The owner's folder, `<root>/<key>`, and in it a work folder per repository (its id, `work` for one that has none), made if
        they are not there, never emptied. None, and nothing said, when there is no root, no repository, or a folder cannot be made:
        its caller works where it worked before. A key at an atelier is opened there by the order `site.open`, and its place said in keys
        of the atelier's runtime (`runtime:sites/<key>[/<repository>]`): nothing is made here."""
        if runner := self._where(key):
            return self._ordered(runner, key, repositories)
        if self._root is None or not repositories:
            return None
        home = self._root / key
        works = tuple(home / (r or "work") for r in repositories)
        try:
            for work in works:
                work.mkdir(parents=True, exist_ok=True)
        except OSError:
            return None
        return Place(home=str(home), works=tuple(map(str, works)))

    def bench(self, key: str) -> str:
        """The owner's bench, `<benches>/<key>`, made if it is not there, never emptied: a folder of its own, apart from its work folders, that
        needs no root and no repository, and standing in none (the runtime), so it needs no `.gitignore`. Empty, and nothing said, when there are no benches or a folder cannot be made."""
        if self._benches is None:
            return ""
        home = self._benches / key
        try:
            home.mkdir(parents=True, exist_ok=True)
        except OSError:
            return ""
        return str(home)

    def keys(self) -> set[str]:
        """The keys that have a folder here (`<root>/<key>`) or a bench (`<benches>/<key>`): opaque, and a file is not one (the benches'
        `.gitignore`). What a counter of owners must stay above, so that no key is given twice. Empty when there is neither root nor benches.
        Every command and every start of the gateway asks this: the listing says each entry's kind, no stat a folder (there is a bench
        for every key ever given)."""
        found: set[str] = set()
        for home in filter(None, (self._root, self._benches)):
            try:
                with os.scandir(home) as entries:
                    found.update(e.name for e in entries if e.is_dir())
            except OSError:
                continue
        return found

    def _ordered(self, runner: str, key: str, repositories: Sequence[str]) -> Place | None:
        """The order `site.open` written for the atelier of `key`, and the place it will make there, with no repository too: a key
        at an atelier never falls back to the Hub (ADR 0106, D5). None when no order can be written."""
        if self._runners is None:
            return None
        body = json.dumps({"key": key, "repositories": list(repositories)})
        self._runners.order(runner, SITE_OPEN, body, key)
        home = f"{SITE_ROOT}:{SITE_DIR}/{key}"
        return Place(home=home, works=tuple(f"{home}/{r or 'work'}" for r in repositories), runner=runner)

    def changes(self, key: str, asked: Sequence[tuple[str, str, Path, Ref, Ref]]) -> Changes:
        """What each head changed against its base, repository by repository `(prefix, name, clone, head, base)`, the prefix being the one
        its files take (empty for the default repository's), read now by the module Git: a ref that is missing adds no file, and `reads`
        says which ref and where it was looked for. A key at an atelier is read on the seat's copy of `name` (`owner/name`), never on the
        clone, and never falls back to it: a closed laptop gives what an open one does. A copy not there yet, or a repository with no name,
        is a read that did not answer (`copied` says which read was on a copy)."""
        remote = bool(self._where(key))
        reads, copied, fresh = [], [], []
        for prefix, name, clone, head, base in asked:
            folder = clone
            if remote:
                found = self._copies.of(name) if self._copies is not None and name else None
                folder = found or self._absent(name)
            # a clone is fetched before it is read, once a minute at most (ADR 0103 D6); a copy is, by `of`
            fresh.append(remote or (self._copies is not None and self._copies.fresh(clone)))
            reads.append((prefix, branch_changes(folder, head, base)))
            copied.append((name or "(owner/name)") if remote else "")
        return replace(merged(reads), copied=tuple(copied), fresh=tuple(fresh))

    def _absent(self, name: str) -> Path:
        """A path no repository is at, so that the module Git says the read did not answer."""
        return (self._root or Path("/")) / ".no-copy" / (name or "none")

    def tree(self, root: Path) -> Tree | None:
        """What git says now of the tree at `root` (its commit, whether it is dirty, its base, what it changed); None when it says nothing."""
        return git.tree(root)

    def home(self, key: str) -> str:
        """The owner's folder, `<root>/<key>`, resolved (a path git says is resolved too) and **not made**: where its worktrees are when
        they are kept in it. Empty with no root, or for a key at an atelier (its folder is not on this host)."""
        return "" if self._root is None or self._where(key) else str((self._root / key).resolve())

    def clone(self, root: Path, drawn: Callable[[Topology], Collection[str]] = lambda _: (), keep: Sequence[Ref] = ()) -> Topology:
        """The shape of the clone at `root` (its trunk and its branches), read by the module Git with no fetch and no lock; the worktrees of
        the branches `drawn` names (and the root's) say their state, and the branch each ref of `keep` finds is said; never None, git that does not answer is `answered=False`."""
        return git.clone_tree(root, drawn, keep)

    def retire(self, root: Path, folder: Path, keep: Callable[[WorktreeState], str]) -> tuple[str, str]:
        """The worktree at `folder` of the clone at `root`, read now, removed by the module Git unless `keep` of what it reads gives a reason
        (554): `("", "")` removed, `(why, "")` kept, `("refused", said)` git said no. The one write of Debussy into a Product (ADR 0063 D3, amended)."""
        return git.retire(root, folder, keep)

    def drift(self, root: Path, commit: str) -> Drifted | None:
        """How far the work folder at `root` is from `commit`, the one deposited, read by the module Git (a light read) and said by its
        `gap`; None when git says nothing (no worktree there)."""
        d = git.drift(root, commit)
        return Drifted(gap(d), d.head, d.ahead, d.modified) if d else None

    def pull(self, url: str, fresh: bool = False) -> Pull | None:
        """The state of the pull request at `url`, as the module Git keeps it a minute, read anew on GitHub if `fresh`: None when it
        cannot be said (not one of GitHub's, `gh` is not there or not logged in, the pull request is not visible to it)."""
        try:
            return self._pulls(url, fresh)
        except DomainError:
            return None

    def releases(self, clone: Path, repository: str, fresh: bool = False) -> Released | None:
        """The release of each merged pull request of `repository` (`owner/name`): the first tag of `clone` that holds its merge commit, the
        clone fetched first if it is a minute old (no prune). Two reads, GitHub's merges (one call) and git's tags (one process a tag), the
        lock of no ledger held. None when either cannot be said: `gh` is not there or refuses, the clone is not."""
        if self._copies is not None:
            self._copies.fresh(clone)
        try:
            merges = self._merges(repository, fresh)
        except DomainError:
            return None
        if not git.is_repository(clone):
            return None
        tagged = git.tagged(clone)
        return Released(tuple(dict.fromkeys(tagged.values())), {n: tagged.get(commit, "") for n, commit in merges.items()})

    def clear(self, key: str) -> list[str]:
        """The owner's bench gone, and its folder with what it holds (its work folders and what was made in them): its owner is deleted, and its
        servers that run are stopped first. A work folder whose work is not pushed is never removed: commits ahead of its upstream
        (`@{upstream}`), a branch never pushed, a file modified, a commit of another local branch on no remote, a stash, a linked worktree
        with work (a linked worktree nested in the folder and not ignored by it counts as a modified file: the folder stays); the others
        go. On a doubt the folder stays: git that does not answer, a repository without a commit, a command that fails. Only a folder
        with no repository (no `.git`) goes. The work folders kept, by path (empty: all is gone, and nothing when it has none)."""
        if self._benches is not None:  # a bench holds no work to protect: it goes whatever is kept, and with no root too
            shutil.rmtree(self._benches / key, ignore_errors=True)
        if runner := self._where(key):
            if self._runners is not None:
                self._runners.order(runner, SITE_CLEAR, json.dumps({"key": key}), key)
            return []  # what the atelier keeps is said by its report
        if self._root is None:
            return []
        self.stop(key, why="stop")  # what runs ends before its folder goes
        home = self._root / key
        kept = [p for p in sorted(home.iterdir()) if p.is_dir() and self._unpushed(p)] if home.is_dir() else []
        for p in home.iterdir() if kept else ():
            if p not in kept:
                shutil.rmtree(p, ignore_errors=True) if p.is_dir() else p.unlink(missing_ok=True)
        if not kept:
            shutil.rmtree(home, ignore_errors=True)
        return list(map(str, kept))

    @staticmethod
    def _unpushed(work: Path) -> bool:
        """Whether the work folder holds what no remote has: commits ahead of its upstream, a branch that has none (ahead unknown), a
        modified file; and, whatever HEAD is, a commit of any local branch on no remote, a stash, a linked worktree with work
        (`git.unpushed`). False only for a folder with no repository; True when git does not answer (the doubt holds)."""
        if not git.is_repository(work):
            return False
        d = git.drift(work, "@{upstream}")
        return d is None or d.ahead is None or d.ahead > 0 or d.modified > 0 or git.unpushed(work)

    def serve(self, key: str, name: str, run: Sequence[str], at: str, cap: int = m.CAP, within: float | None = None) -> Server:
        """The server `name` of the owner `key` launched: `run` (`{port}` replaced) in `at`, a folder of the key's own (`work`, `api/web`; relative to `<root>/<key>`), in a group of its own, its port asked of the
        OS, its environment `env`'s plus `PORT` and `HOST=127.0.0.1`, its output in the log. One that is `starting` or `up` is given back
        as it is, never a second; one that is `off` or `failed` is launched anew, its log cut. `not_found` (`SERVER_CWD`) when there is no root, or `at` is absolute, leaves the key's folder or is not a folder;
        refused `SERVERS`, naming those that live, when `cap` servers already live under the root (counted under the lock: two launches
        never both take the last place). `within`: the seconds it has to answer, kept in its record (None: the default of the worksite)."""
        if self._root is None:
            raise not_found("WORKSITE", "pas de dossier de travail : aucun serveur à lancer")
        cwd = self._folder(key, at)
        with self._locked():
            files = self._files(key, name)
            if (found := self._judged(files)) and found.state in ("starting", "up"):
                return self._shown(name, files, found)
            if len(live := self._live(time.time())) >= cap:
                raise refused(
                    "SERVERS",
                    f"{len(live)}/{cap} serveur{'s' if len(live) > 1 else ''} en cours : "
                    + ", ".join(m.said(k, n, r.started, time.time()) for k, n, r in live),
                )
            port = _free_port()
            files.log.write_bytes(b"")
            files.rc.unlink(missing_ok=True)
            try:
                with files.log.open("ab") as log:
                    leader = subprocess.Popen(
                        [*_LEADER, str(files.rc), *m.argv(run, port)],
                        cwd=cwd,
                        env={**self._env(), "PORT": str(port), "HOST": "127.0.0.1"},
                        stdin=subprocess.DEVNULL,
                        stdout=log,
                        stderr=subprocess.STDOUT,
                        start_new_session=True,
                    )
            except OSError as e:
                raise not_found("SERVER_CWD", f"le serveur ne se lance pas dans {at} : {e.strerror}") from None
            record = Record("starting", port, leader.pid, _lstart(leader.pid), time.time(), within=within or 0.0)
            _write(files.record, record)
            return self._shown(name, files, record)

    def once(self, key: str, run: Sequence[str], within: float) -> Ran:
        """`run` run to its end in the bench of `key` (outside any repository), its environment `env`'s, no input, its output kept, in a group of its own
        that is told to end then killed (`_end`) once `within` seconds are over. Nothing is held while it runs. `not_found` (`BENCH`) when the key has no bench."""
        if not (home := self.bench(key)):
            raise not_found("BENCH", f"{key} : pas d'établi, rien n'y tourne")
        started = time.monotonic()
        with tempfile.TemporaryFile() as out:
            try:
                leader = subprocess.Popen(
                    list(run),
                    cwd=home,
                    env=dict(self._env()),
                    stdin=subprocess.DEVNULL,
                    stdout=out,
                    stderr=subprocess.STDOUT,
                    start_new_session=True,
                )
            except OSError as e:
                return Ran(None, f"{run[0]} : {e.strerror}", False, 0.0)
            timed_out, code = False, None
            try:
                code = leader.wait(timeout=within)
            except subprocess.TimeoutExpired:
                timed_out = True
            finally:  # a delay, an interruption or an error: the group ends, with what the command left running in it
                self._end(leader.pid)
                leader.wait()
            out.seek(0, os.SEEK_END)
            out.seek(max(0, out.tell() - 4 * TAIL_MAX))
            tail = out.read().decode("utf-8", errors="replace")[-TAIL_MAX:]
        return Ran(code, tail, timed_out, time.monotonic() - started)

    def _folder(self, key: str, at: str) -> Path:
        """`at` resolved under the folder of `key`: not found (`SERVER_CWD`) when it is absolute, goes out by `..`, or is no folder."""
        assert self._root is not None
        home = (self._root / key).resolve()
        folder = (home / at).resolve() if at and not Path(at).is_absolute() else None
        if folder is None or not folder.is_relative_to(home):
            raise not_found("SERVER_CWD", f"le serveur se lance dans un dossier de sa clé, pas dans {at!r}")
        if not folder.is_dir():
            raise not_found("SERVER_CWD", f"le dossier {at} n'existe pas : le dossier de travail est-il là ?")
        return folder

    def server(self, key: str, name: str) -> Server:
        """The server `name` of `key` as it is now: its record read, judged on its process, its port and its code (the transition written
        as it is read, a `timeout` or an exit ending the group), the end of its log. Off, with nothing else, when it was never launched."""
        if self._root is None:
            return Server(name, within=int(self._within))
        with self._locked():
            files = self._files(key, name)
            return self._shown(name, files, self._judged(files))

    def stop(self, key: str, name: str = "", why: str = "manual") -> list[Server]:
        """The servers of `key` (only `name` if given) as they are once those `starting` or `up` are told to end: the group gets `grace`
        seconds, then is killed, and the server is `off` with `why`. A server that is `off` or `failed` stays as it is."""
        if self._root is None:
            return []
        with self._locked():
            folder = self._root / key / "serve"
            names = [name] if name else sorted(p.stem for p in folder.glob("*.json")) if folder.is_dir() else []
            out = []
            for n in names:
                files = self._files(key, n)
                if (found := self._judged(files)) and found.state in ("starting", "up"):
                    self._end(found.pid)
                    found = replace(found, state="off", why=why)
                    _write(files.record, found)
                out.append(self._shown(n, files, found))
            return out

    def servers(self) -> list[tuple[str, Server]]:
        """The servers that live (`starting` or `up`) under the root, each judged now (a transition is written as it is read), the oldest
        first, with the key of its owner. Empty with no root."""
        if self._root is None:
            return []
        with self._locked():
            return [(k, self._shown(n, self._files(k, n), r)) for k, n, r in self._live(time.time())]

    def sweep(self, now: float) -> list[tuple[str, Server]]:
        """Every record under the root judged at `now`, by the one rule a read applies: an `up` server past its end of life is stopped
        (`expired`), a `starting` one that has not answered in time has failed (`timeout`), a record whose leader is gone or is no longer
        the one recorded is `off` (`lost`), nothing killed on a pid that may be another's, an orphan of a gateway that fell, alive with its
        start time, is taken again as it is; one that listens beyond the loopback has failed (`exposed`). The servers that moved, with
        their key, in the order of the records."""
        if self._root is None:
            return []
        moved = []
        with self._locked():
            for key, name in self._records():
                files = self._files(key, name)
                before = _read(files.record)
                if before is None or before.state not in ("starting", "up"):
                    continue
                after = self._judged(files, now)
                if after is not None and (after.state, after.why) != (before.state, before.why):
                    moved.append((key, self._shown(name, files, after)))
        return moved

    def _records(self) -> list[tuple[str, str]]:
        """The `(key, name)` of every record under the root, sorted."""
        assert self._root is not None
        return sorted((p.parent.parent.name, p.stem) for p in self._root.glob("*/serve/*.json"))

    def _live(self, now: float) -> list[tuple[str, str, Record]]:
        """The records that are `starting` or `up` once judged at `now`, the oldest launch first. Under the lock."""
        live = []
        for key, name in self._records():
            record = self._judged(self._files(key, name), now)
            if record is not None and record.state in ("starting", "up"):
                live.append((key, name, record))
        return sorted(live, key=lambda x: x[2].started)

    @contextmanager
    def _locked(self) -> Iterator[None]:
        """The lock of the root, held for a read-modify-write of any record: two processes (the gateway, a command) do not interleave."""
        assert self._root is not None
        self._root.mkdir(parents=True, exist_ok=True)
        with (self._root / ".serve.lock").open("a") as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            yield

    def _files(self, key: str, name: str) -> _Files:
        assert self._root is not None
        if not _WORD.fullmatch(key) or not _WORD.fullmatch(name):
            raise ValueError(f"a server is named by words, not {key!r}/{name!r}")
        folder = self._root / key / "serve"
        folder.mkdir(parents=True, exist_ok=True)
        return _Files(folder / f"{name}.json", folder / f"{name}.log", folder / f"{name}.rc")

    def _judged(self, files: _Files, now: float | None = None) -> Record | None:
        """The record, judged on what is observed at `now` (the present by default) and written when it moved; the group ended when the
        judgement asks it. The leader is the one recorded when its start time is (or, with its command ended and the leader gone, when
        `ps` finds nobody): else the pid is another's, and nothing is signalled. The addresses it listens on are looked at as it comes up
        and at most once a minute after (`checked`), when `lsof` can say."""
        found = _read(files.record)
        if found is None or found.state not in ("starting", "up"):
            return found
        now = time.time() if now is None else now
        alive = _alive(found.pid)  # before the code: the leader writes it, then ends; read after, a leader seen gone has said it
        code = _code(files.rc)
        start = _lstart(found.pid) if alive else ""
        same = not found.lstart or start == found.lstart or (not start and code is not None)
        answers = alive and same and found.state == "starting" and _answers(found.port)
        due = alive and same and (answers or (found.state == "up" and now - found.checked >= m.CHECK_EVERY))
        listens = _listening(found.pid) if due else None
        record, act = m.judge(
            found, alive, code, answers, now, found.within or self._within, same=same, exposed=listens is not None and m.exposed(listens)
        )
        if listens is not None and record.state == "up":
            record = replace(record, checked=now)
            act = "write" if act == "none" else act
        if act == "stop":
            self._end(found.pid)
        if act != "none":
            _write(files.record, record)
        return record

    def _shown(self, name: str, files: _Files, record: Record | None) -> Server:
        return m.shown(name, record, _tail(files.log), (record.within if record else 0) or self._within)

    def _end(self, pgid: int) -> None:
        """The group told to end, killed once `grace` is over, and reaped when it is ours."""
        _signal(pgid, signal.SIGTERM)
        end = time.monotonic() + self._grace
        while _alive(pgid) and time.monotonic() < end:
            time.sleep(0.02)
        if _alive(pgid):
            _signal(pgid, signal.SIGKILL)
            while _alive(pgid) and time.monotonic() < end + 2:
                time.sleep(0.02)


class _Files:
    def __init__(self, record: Path, log: Path, rc: Path):
        self.record, self.log, self.rc = record, log, rc


def _free_port() -> int:
    """A port the OS gives for 127.0.0.1, free now: bound to 0, read, closed."""
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _answers(port: int) -> bool:
    try:
        socket.create_connection(("127.0.0.1", port), timeout=0.3).close()
    except OSError:
        return False
    return True


def _alive(pgid: int) -> bool:
    """Whether the group still runs (`runs`). A leader that is our child and has ended is reaped here, so that no zombie is left of it."""
    with suppress(ChildProcessError):
        os.waitpid(pgid, os.WNOHANG)
    return runs(pgid)


def _signal(pgid: int, sig: int) -> None:
    with suppress(ProcessLookupError, PermissionError):
        os.killpg(pgid, sig)


def _lstart(pid: int) -> str:
    """The start time `ps` gives a process: recorded at the launch, so that a later pid reused can be told from this one."""
    try:
        done = subprocess.run(["ps", "-o", "lstart=", "-p", str(pid)], capture_output=True, text=True, timeout=5)
    except OSError, subprocess.SubprocessError:
        return ""
    return done.stdout.strip()


def _listening(pgid: int) -> list[str] | None:
    """The addresses the group listens on, as `lsof -Fn` says them (`n127.0.0.1:5173`); None when `lsof` is not there or does not answer:
    then nothing is judged, a silent guard being better than a wrong stop."""
    try:
        done = subprocess.run(
            ["lsof", "-nP", "-a", "-g", str(pgid), "-iTCP", "-sTCP:LISTEN", "-Fn"], capture_output=True, text=True, timeout=5
        )
    except OSError, subprocess.SubprocessError:
        return None
    return done.stdout.splitlines()


def _code(rc: Path) -> int | None:
    try:
        return int(rc.read_text().strip())
    except OSError, ValueError:
        return None


def _read(path: Path) -> Record | None:
    try:
        return Record(**json.loads(path.read_text()))
    except OSError, ValueError, TypeError:
        return None


def _write(path: Path, r: Record) -> None:
    building = path.with_name(f".{path.name}.{os.getpid()}")
    building.write_text(json.dumps(asdict(r)))
    building.replace(path)


def _tail(log: Path) -> str:
    """The end of a log as text (its last 64 KiB, cut on a character), empty when there is none."""
    try:
        with log.open("rb") as f:
            f.seek(0, os.SEEK_END)
            f.seek(max(0, f.tell() - _TAIL_BYTES))
            return f.read().decode("utf-8", errors="replace")
    except OSError:
        return ""
