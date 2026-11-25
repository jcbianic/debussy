"""service: `Worksites`, where each owner works apart from every other (ADR 0083). It touches the disk and asks the module Git, the lock
of no ledger held: it has none.

    Worksites(root, pulls=)       `root`: where each owner has its folder (None: no folder is made); `pulls`: a pull request's state
    open(key, repositories)       the owner's folder and a work folder per repository, made now, empty; None when none can be made
    changes(branch, clones)       what the branch changed in each clone, `(prefix, path)`, read now
    tree(root)                    what git says of a tree now (`git.tree`); None when it says nothing
    pull(url, fresh)              the state of the pull request at `url`, as the module Git keeps it, anew if `fresh`; None when it cannot be said
    clear(key)                    the owner's folder gone, with all it holds
    serve(key, name, run, cwd)    a server launched, in a process group of its own, at the port the OS gave; the one that lives is given back, never two
    server(key, name)             its record read and judged now, a transition written as it is read (`Server`)
    stop(key, name, why)          the group of a server (of every server of the key, with no name) told to end, killed after the grace; off with `why`

A server is a record `<root>/<key>/serve/<name>.json`, beside its `.log` and `.rc` (the code its command ended with), no table; each read,
modify and write is under a `flock` of `<root>/.serve.lock`, and a record is written by a temporary file then `replace` (ADR 0097)."""

from __future__ import annotations

import fcntl
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import time
from collections.abc import Callable, Iterator, Mapping, Sequence
from contextlib import contextmanager, suppress
from dataclasses import asdict, replace
from pathlib import Path

from debussy import git
from debussy.git import Pull, Tree, branch_changes
from debussy.kernel.errors import DomainError, not_found
from debussy.worksite import model as m
from debussy.worksite.model import Changes, Drifted, Place, Record, Server, gap, merged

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
    ):
        """`env`: the environment a server is launched with (asked at each launch); `grace`, `within`: the seconds a group gets to end
        before it is killed, and a server to answer before it has failed."""
        self._root, self._pulls, self._env, self._grace, self._within = root, pulls, env, grace, within

    def open(self, key: str, repositories: Sequence[str]) -> Place | None:
        """The owner's folder, `<root>/<key>`, and in it a work folder per repository (its id, `work` for one that has none), made if
        they are not there, never emptied. None, and nothing said, when there is no root, no repository, or a folder cannot be made:
        its caller works where it worked before."""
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

    def changes(self, branch: str, clones: Sequence[tuple[str, Path]]) -> Changes:
        """What `branch` changed in each clone, by the prefix its files take (empty for the default repository's), read now by the module
        Git: a clone where git finds no such branch adds nothing; no branch anywhere, empty `Changes`."""
        return merged([(prefix, branch_changes(path, branch)) for prefix, path in clones])

    def tree(self, root: Path) -> Tree | None:
        """What git says now of the tree at `root` (its commit, whether it is dirty, its base, what it changed); None when it says nothing."""
        return git.tree(root)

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

    def clear(self, key: str) -> None:
        """The owner's folder gone, with what it holds (its work folders and what was made in them): its owner is deleted. Nothing
        when it has none."""
        if self._root is not None:
            shutil.rmtree(self._root / key, ignore_errors=True)

    def serve(self, key: str, name: str, run: Sequence[str], cwd: str) -> Server:
        """The server `name` of the owner `key` launched: `run` (`{port}` replaced) in `cwd`, in a group of its own, its port asked of the
        OS, its environment `env`'s plus `PORT` and `HOST=127.0.0.1`, its output in the log. One that is `starting` or `up` is given back
        as it is, never a second; one that is `off` or `failed` is launched anew, its log cut. `not_found` when there is no root or `cwd`."""
        if self._root is None:
            raise not_found("WORKSITE", "pas de dossier de travail : aucun serveur à lancer")
        with self._locked():
            files = self._files(key, name)
            if (found := self._judged(files)) and found.state in ("starting", "up"):
                return self._shown(name, files, found)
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
                raise not_found("SERVER_CWD", f"le serveur ne se lance pas dans {cwd} : {e.strerror}") from None
            record = Record("starting", port, leader.pid, _lstart(leader.pid), time.time())
            _write(files.record, record)
            return self._shown(name, files, record)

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

    def _judged(self, files: _Files) -> Record | None:
        """The record, judged on what is observed now and written when it moved; the group ended when the judgement asks it."""
        found = _read(files.record)
        if found is None or found.state not in ("starting", "up"):
            return found
        code = _code(files.rc)
        alive = _alive(found.pid)
        record, act = m.judge(found, alive, code, alive and found.state == "starting" and _answers(found.port), time.time(), self._within)
        if act == "stop":
            self._end(found.pid)
        if act != "none":
            _write(files.record, record)
        return record

    def _shown(self, name: str, files: _Files, record: Record | None) -> Server:
        return m.shown(name, record, _tail(files.log), self._within)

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
    """Whether the group exists. A leader that is our child and has ended is reaped here, so that it is no zombie keeping the group alive."""
    with suppress(ChildProcessError):
        os.waitpid(pgid, os.WNOHANG)
    try:
        os.killpg(pgid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    return True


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
