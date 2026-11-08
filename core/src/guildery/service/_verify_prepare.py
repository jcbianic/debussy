"""_verify_prepare: the git and worktree side of a verification: `Worktrees`, what the queue asks of the product's checkout and its
worktrees (reads, the release / deps / auto worktrees brought to the commit to verify, the ledger of a green run, the heal of a branch
held elsewhere), and bin/ci-prep (`_Prep`: a worktree ready for make ci).

`Worktrees` is built by `Verifier` and handed to the queue's collaborators (`Admission`, `Worker`, `Feeder`): each gets the one thing it
reads git and the worktrees through, and none reads the state of another."""
from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path
from typing import Callable

from guildery.repository.git import Git, GitError
from guildery.repository.github import Github, GithubError
from guildery.repository.state_store import StateStore
from guildery.service import _verify_queue as _vq
from guildery.service._pr_config import Refused


_GIB = 1024 ** 3
_METRICS = "docs/architecture/metrics-history.md"
# Same dirtiness as the product's scripts/ci.sh git_dirty(): the metrics ledger a run rewrites is not a change.
_DIRTY_PATHSPEC = ("--", ".", f":!{_METRICS}")


class _PrepFailed(Exception):
    pass


_CORRUPT_LINE = re.compile(r"^error .*(corrupt|Extracting tar content|[Ii]ntegrity|EINTEGRITY)")
_URL_PKG = re.compile(r"https?://\S+?/((?:@[^/\s]+/)?[^/\s@]+)/-/")
_QUOTED_PKG = re.compile(r'[Ii]ntegrity check failed for "((?:@[^/"]+/)?[^"@]+)')
_PORT = 3100
_PW_OVERRIDE = "/opt/pw-browsers/chromium"


class _Prep:
    """bin/ci-prep's steps, in order, stopping at the first failure: disque (MIN_FREE_GIB free on /, on the
    worktree's volume and on the cache's), yarn (install; a corrupt archive of the shared cache cleaned and
    retried once: réparé), postgres (the test database answers), playwright (the browsers it needs), port 3100
    (nothing listens). Nothing scripts/ci.sh does itself is redone here."""

    def __init__(self, wt: Path, env: dict, shell: Callable, say: Callable[[str, str], None], min_free_gib: float):
        self.wt, self.env, self.shell, self._say, self.min_free = wt, env, shell, say, min_free_gib

    def run(self) -> dict:
        steps = [("disque", self._disk), ("yarn", self._yarn), ("postgres", self._postgres),
                 ("playwright", self._playwright), (f"port {_PORT}", self._port)]
        prep: dict[str, str] = {}
        failed = detail = None
        for name, fn in steps:
            self.say(f"{name}…")
            try:
                prep[name] = fn()
            except _PrepFailed as e:
                prep[name], failed, detail = "échec", name, str(e)
                self.say(f"{name} : échec : {detail}")
                break
            self.say(f"{name} : {prep[name]}")
        return {"prep": prep, "failed": failed, "detail": detail}

    def say(self, msg: str) -> None:
        self._say("ci-prep", msg)

    def _sh(self, cmd: list[str], cwd: Path, timeout: int) -> tuple[int, str]:
        """Run, echo its output (the run's log), return (exit code, output)."""
        try:
            rc, text = self.shell(cmd, cwd, self.env, timeout)
        except TimeoutError:
            raise _PrepFailed(f"`{' '.join(cmd[:3])}` still running after {timeout} s")
        except OSError as e:
            raise _PrepFailed(f"`{cmd[0]}`: {e}")
        if text.strip():
            self._say("echo", text.rstrip())
        return rc, text

    def _disk(self) -> str:
        seen, low = set(), []
        for path in ("/", str(self.wt), self.env.get("GUILDERY_CACHE") or ""):
            if not path or not os.path.isdir(path):
                continue
            st = os.stat(path)
            if st.st_dev in seen:
                continue
            seen.add(st.st_dev)
            vfs = os.statvfs(path)
            free = vfs.f_bavail * vfs.f_frsize / _GIB
            self.say(f"disque : {path} {free:.1f} Gio libres")
            if free < self.min_free:
                low.append(f"{path} {free:.1f} Gio libres")
        if low:
            raise _PrepFailed(f"{', '.join(low)} (< {self.min_free:g} Gio) : la purge reste ta décision")
        return "ok"

    @staticmethod
    def _corrupt_packages(output: str) -> list[str]:
        pkgs = []
        for line in output.splitlines():
            if _CORRUPT_LINE.search(line) and (m := _URL_PKG.search(line) or _QUOTED_PKG.search(line)) and m[1] not in pkgs:
                pkgs.append(m[1])
        return pkgs

    def _yarn(self) -> str:
        fe = self.wt / "frontend"
        cache = self.env.get("YARN_CACHE_FOLDER")
        mutex = ["--mutex", f"file:{cache}/.mutex"] if cache else []
        # --ignore-engines as bin/stack: jsdoc-type-pratt-parser 9.2.1 wants node >=24.15, host 24.12; yarn 1 refuses it.
        install = ["yarn", "install", "--frozen-lockfile", "--ignore-engines", *mutex]
        rc, out = self._sh(install, fe, 1800)
        if rc == 0:
            return "ok"
        pkgs = self._corrupt_packages(out)
        if not pkgs:
            raise _PrepFailed(f"yarn install exited {rc}: {(out.strip().splitlines() or ['?'])[-1][:300]}")
        self.say(f"yarn : archive corrompue dans le cache ({', '.join(pkgs)}) : yarn cache clean, puis un nouvel essai")
        rc, out = self._sh(["yarn", "cache", "clean", *pkgs, *mutex], fe, 300)
        if rc:
            raise _PrepFailed(f"yarn cache clean {' '.join(pkgs)} exited {rc}")
        rc, out = self._sh(install, fe, 1800)
        if rc:
            raise _PrepFailed(f"yarn install exited {rc} after cleaning {', '.join(pkgs)}: "
                              f"{(out.strip().splitlines() or ['?'])[-1][:300]}")
        return "réparé"

    def _postgres(self) -> str:
        rc, out = self._sh(["bash", "scripts/ensure-db.sh"], self.wt, 180)
        if rc:
            raise _PrepFailed(f"scripts/ensure-db.sh exited {rc}: {(out.strip().splitlines() or ['?'])[-1][:300]}")
        return "ok"

    def _playwright(self) -> str:
        exe = self.env.get("PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH") or (_PW_OVERRIDE if os.path.exists(_PW_OVERRIDE) else "")
        if exe:   # scripts/ci.sh points Playwright at it: nothing else is used
            if not os.path.exists(exe):
                raise _PrepFailed(f"PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH={exe} n'existe pas")
            return "ok"
        pw = self.wt / "frontend/node_modules/.bin/playwright"
        if not pw.exists():
            raise _PrepFailed(f"{pw} absent (yarn install incomplet ?)")
        rc, out = self._sh([str(pw), "install", "--dry-run", "chromium"], self.wt / "frontend", 120)
        places = sorted(set(re.findall(r"Install location:\s+(\S+)", out)))
        if rc or not places:
            raise _PrepFailed(f"`playwright install --dry-run chromium` exited {rc} without install locations")
        missing = [p for p in places if not os.path.exists(os.path.join(p, "INSTALLATION_COMPLETE"))]
        if missing:
            raise _PrepFailed(f"navigateurs absents : {', '.join(missing)} (`npx playwright install chromium` dans frontend/)")
        return "ok"

    def _port(self) -> str:
        """Read-only: a LISTEN socket (state 0A) on the port in /proc/net/tcp{,6}."""
        for table in ("/proc/net/tcp", "/proc/net/tcp6"):
            try:
                rows = Path(table).read_text().splitlines()[1:]
            except OSError:
                continue
            for row in rows:
                f = row.split()
                if len(f) > 3 and f[3] == "0A" and int(f[1].rsplit(":", 1)[1], 16) == _PORT:
                    raise _PrepFailed(f"un processus écoute déjà sur :{_PORT} (un autre make ci ? `ss -ltnp 'sport = :{_PORT}'`)")
        return "ok"


class Worktrees:
    """What a verification needs of git and of the worktrees: reads and the few writes `Git` has no verb for, the ledger
    the product keeps, the heal of a release branch held elsewhere, the worktrees of a release, a deps lot and an auto lot, ci-prep.

    `product`: the product checkout; `git(cwd)`: the `Git` port on a folder; `github`: the PRs open onto a release branch; `store`: the
    `verify.healed` events; `shell(argv, cwd, env, timeout)`: runs a command -> (exit code, output), TimeoutError when it ran too long;
    `environ`, `cache_env`: the environment of the runs, and what guildery.conf exports on top of it for ci-prep; `min_free_gib`: the room
    ci-prep wants; `say(tag, text)`: where progress and refusals go (tags verify, refused, ci-prep). A refusal that stops a command is a
    `Refused`.

    Reads: `worktree_of`, `release_paths`, `auto_paths`, `head_of`, `is_dirty`, `ledger_green`, `fresh_ledger`, `open_prs_onto`,
    `origin_head`, and, for the scans, `worktrees`, `fetch_auto_refs`, `main_is_ancestor_of`. Writes: `prepare(kind, key)` (the worktree of
    a release, a deps lot or an auto lot, at origin's head), `commit_ledger(req)`, and `prep(wt, say)` (ci-prep)."""

    def __init__(self, product: Path, *, git: Callable[[Path | str], Git], github: Github, store: StateStore, shell: Callable,
                 environ: dict, cache_env: dict, min_free_gib: float, say: Callable[[str, str], None]):
        self._product, self._git_for, self._github, self._store, self._shell = product, git, github, store, shell
        self._environ, self._cache_env, self._min_free_gib, self._say = environ, cache_env, min_free_gib, say

    def _log(self, msg: str) -> None:
        self._say("verify", msg)

    def _refuse(self, msg: str) -> None:
        self._say("refused", msg)
        raise Refused(msg)

    def prep(self, wt: Path, say: Callable[[str, str], None]) -> dict:
        """bin/ci-prep on the worktree `wt`: {prep: {step: result}, failed, detail}. Refused when it is not a product worktree."""
        if not (wt / "frontend/package.json").is_file() or not (wt / "scripts/ci.sh").is_file():
            raise Refused(f"{wt} is not a product worktree")
        return _Prep(wt, {**self._environ, **self._cache_env}, self._shell, say, self._min_free_gib).run()

    def worktree_of(self, branch: str) -> Path:
        return self._product / ".claude/worktrees" / branch

    def head_of(self, wt: Path) -> str:
        """HEAD of the worktree; "" when git fails."""
        return self._out(wt, "rev-parse", "HEAD")

    def worktrees(self) -> list[Path]:
        """Every worktree of the product (git worktree list)."""
        return [Path(line[9:]) for line in self._out(self._product, "worktree", "list", "--porcelain").splitlines()
                if line.startswith("worktree ")]

    def fetch_auto_refs(self) -> None:
        """origin's main and auto/* branches fetched; GitError when git says no."""
        self._git_for(self._product).fetch("+refs/heads/main:refs/remotes/origin/main", "+refs/heads/auto/*:refs/remotes/origin/auto/*")

    def main_is_ancestor_of(self, sha: str) -> bool:
        """origin/main is an ancestor of `sha` (in the product's checkout)."""
        return self._ok(self._product, "merge-base", "--is-ancestor", "refs/remotes/origin/main", sha)

    def prepare(self, kind: str, key: str) -> tuple[str, Path, str]:
        """The worktree of a make ci of `kind` (release, deps or auto) for `key`, at origin's head: (branch, worktree, sha); Refused."""
        return {"release": self._prepare_release, "deps": self._prepare_deps, "auto": self._prepare_auto}[kind](key)

    def _out(self, wt: Path, *args: str) -> str:
        """stdout of a read-only git command in `wt`; "" when git fails."""
        try:
            return self._git_for(wt).read(*args)
        except GitError:
            return ""

    def _ok(self, wt: Path, *args: str) -> bool:
        try:
            self._git_for(wt).read(*args)
            return True
        except GitError:
            return False

    @staticmethod
    def _write_git(wt: Path, *args: str) -> subprocess.CompletedProcess:
        """A git write `Git` has no verb for (worktree add/remove, branch -D, checkout --, merge --ff-only,
        commit, a plain push, reset --keep)."""
        return subprocess.run(["git", "-C", str(wt), *args], capture_output=True, text=True)

    def is_dirty(self, wt: Path) -> bool:
        return bool(self._out(wt, "status", "--porcelain", *_DIRTY_PATHSPEC))

    def ledger_green(self, wt: Path, sha: str) -> tuple[bool, str]:
        """`make ci-status` in the worktree: exit 0 = a green, clean-tree fast run covers this commit."""
        try:
            rc, text = self._shell(["make", "-s", "ci-status", "MODE=fast", f"COMMIT={sha}"], wt, self._environ, None)
        except OSError as e:
            return False, str(e)
        return rc == 0, text.strip()

    def fresh_ledger(self, wt: Path, sha: str, since: float) -> dict | None:
        """The make ci ledger of this commit if this run wrote it (not one left by an earlier run)."""
        p = wt / "logs/ci/runs" / f"{sha}.full"
        try:
            if p.stat().st_mtime < since:
                return None
        except OSError:
            return None
        return _vq.read_ledger(str(p))

    def release_paths(self, v: str) -> tuple[str, Path]:
        return f"release/{v}", self.worktree_of(f"release-{v}")

    def open_prs_onto(self, branch: str) -> list[int] | None:
        """PRs open onto the release branch (its own PR to main has it as head, not base); None: gh failed."""
        try:
            return [int(p["number"]) for p in self._github.prs(base=branch, fields="number", limit=1000)]
        except GithubError:
            return None

    def origin_head(self, wt: Path, branch: str) -> str | None:
        try:
            self._git_for(wt).fetch(branch)
        except GitError:
            return None
        return self._out(wt, "rev-parse", "--verify", "-q", f"refs/remotes/origin/{branch}") or None

    def _holder_of(self, branch: str) -> Path | None:
        """The worktree that has `branch` checked out, if any."""
        wt = None
        for line in self._out(self._product, "worktree", "list", "--porcelain").splitlines():
            if line.startswith("worktree "):
                wt = Path(line[9:])
            elif line == f"branch refs/heads/{branch}":
                return wt
        return None

    def _holds_nothing(self, wt: Path, branch: str) -> bool:
        """The worktree has no local commit missing from origin: `git cherry origin/<branch>` succeeds and
        lists no `+`. False when git can't say."""
        try:
            out = self._git_for(wt).read("cherry", f"origin/{branch}")
        except GitError:
            return False
        return not any(line.startswith("+") for line in out.splitlines())

    def _heal_own(self, v: str, branch: str, wt: Path, why: str) -> bool:
        """The queue's own worktree, dirty or diverged, holds nothing of anyone's when `git cherry
        origin/<branch>` lists no `+` (no local commit missing from origin): removed with its local branch, so
        it is made again from origin. False, nothing touched, when a commit is there or git can't say."""
        if not self._holds_nothing(wt, branch):
            return False
        for args in (("worktree", "remove", "--force", str(wt)), ("branch", "-D", branch)):
            q = self._write_git(self._product, *args)
            if q.returncode:
                self._refuse(f"cannot heal {wt}: git {' '.join(args[:2])}: {q.stderr.strip()}")
        self._log(f"release {v}: worktree {wt} {why}, no local commit (git cherry): removed with {branch}, made again from origin")
        self._store.log("verify.healed", version=v, what=f"worktree {wt} and branch {branch} removed, made again from origin/{branch}",
                        why=f"{why}, git cherry origin/{branch} lists no local commit")
        return True

    def _free_branch(self, v: str, branch: str, wt: Path) -> None:
        """The release branch checked out by another worktree, clean and with no commit missing from origin
        (_holds_nothing: at origin's head, behind it after a push, or diverged by a rewrite of the same
        patches): detached there (nothing of it changes, its commits stay reachable), so the queue's worktree
        can take the branch. Dirty, or a local commit, or git can't say: left, the add then refuses."""
        other = self._holder_of(branch)
        if other is None or other == wt:
            return
        clean = not self._out(other, "status", "--porcelain")
        if not clean or not self._holds_nothing(other, branch):
            return
        at = self._out(other, "rev-parse", "HEAD")
        try:
            self._git_for(other).worktree(other, "HEAD")
        except GitError:
            return
        self._log(f"release {v}: {branch} held by {other} (clean, nothing missing from origin): detached there at {at[:8]}")
        self._store.log("verify.healed", version=v, what=f"worktree {other} detached at {at[:8]}",
                        why=f"it held {branch}, clean, git cherry origin/{branch} lists no local commit, "
                            "and the final make ci's worktree needs the branch")

    def _prepare_release(self, v: str) -> tuple[str, Path, str]:
        """The release's own worktree, on release/<v>, created or fast-forwarded to origin. Dirty or diverged
        with no local commit missing from origin (git cherry): healed, made again from origin (_heal_own); with
        one, refused: the queue never resets nor forces a branch. The branch held by another worktree, clean
        with no commit missing from origin (git cherry): detached there first (_free_branch). A metrics row a
        previous run wrote and nobody committed (red, push refused) is dropped first: the next run rewrites it.
        Each heal is an event verify.healed."""
        product = self._product
        branch, wt = self.release_paths(v)
        if not self.origin_head(product, branch):
            self._refuse(f"cannot fetch {branch} from origin")
        healed = False
        while True:
            if not wt.is_dir():
                local = self._ok(product, "rev-parse", "--verify", "-q", f"refs/heads/{branch}")
                if local:
                    self._free_branch(v, branch, wt)
                p = (self._write_git(product, "worktree", "add", "-q", str(wt), branch) if local
                     else self._write_git(product, "worktree", "add", "-q", "--track", "-b", branch, str(wt), f"origin/{branch}"))
                if p.returncode:
                    self._refuse(f"cannot create {wt} on {branch}: {p.stderr.strip()}")
                self._log(f"release {v}: worktree {wt} created on {branch}")
            if self._out(wt, "rev-parse", "--abbrev-ref", "HEAD") != branch:
                self._refuse(f"{wt} is not on {branch}")
            self._write_git(wt, "checkout", "-q", "--", _METRICS)
            dirty = self.is_dirty(wt)
            diverged = not self._ok(wt, "merge-base", "--is-ancestor", "HEAD", f"origin/{branch}")
            if not (dirty or diverged):
                break
            why = "dirty" if dirty else "diverged from origin"
            if healed or not self._heal_own(v, branch, wt, why):
                if dirty:
                    self._refuse(f"worktree {wt} is dirty: the final make ci runs on a clean tree only"
                                 + ("" if healed else f"; `git -C {wt} cherry origin/{branch}` lists a local commit: not healed"))
                self._refuse(f"{branch} in {wt} has diverged from origin/{branch} (rebased since?): "
                             f"`git -C {wt} cherry origin/{branch}` lists the local commits missing from origin")
            healed = True
        p = self._write_git(wt, "merge", "-q", "--ff-only", f"origin/{branch}")
        if p.returncode:
            self._refuse(f"cannot fast-forward {wt} to origin/{branch}: {p.stderr.strip()}")
        return branch, wt, self._out(wt, "rev-parse", "HEAD")

    def _prepare_detached(self, kind: str, key: str, branch: str, wt: Path) -> tuple[str, Path, str]:
        """A deps or auto lot's own worktree, detached at origin/<branch> (its builders' worktree holds the
        branch), created or moved to origin's head. Refused when dirty. A run commits nothing there: the metrics
        row the last one wrote is dropped first."""
        product = self._product
        head = self.origin_head(product, branch)
        if not head:
            self._refuse(f"cannot fetch {branch} from origin: push it first")
        if not wt.is_dir():
            p = self._write_git(product, "worktree", "add", "-q", "--detach", str(wt), head)
            if p.returncode:
                self._refuse(f"cannot create {wt} at {branch}: {p.stderr.strip()}")
            self._log(f"{kind} {key}: worktree {wt} created at {head[:8]}")
        self._write_git(wt, "checkout", "-q", "--", _METRICS)
        if self.is_dirty(wt):
            self._refuse(f"worktree {wt} is dirty: the {kind} make ci runs on a clean tree only")
        p = self._write_git(wt, "checkout", "-q", "--detach", head)
        if p.returncode:
            self._refuse(f"cannot move {wt} to origin/{branch}: {p.stderr.strip()}")
        return branch, wt, self._out(wt, "rev-parse", "HEAD")

    def _prepare_deps(self, m: str) -> tuple[str, Path, str]:
        return self._prepare_detached("deps", m, f"deps/{m}", self.worktree_of(f"deps-{m}"))

    @staticmethod
    def auto_paths(d: str) -> tuple[str, str]:
        """auto-full-<d>, never auto/<d>: that one is the lot's builders' and its ci-fast requests'."""
        return f"auto/{d}", f"auto-full-{d}"

    def _prepare_auto(self, d: str) -> tuple[str, Path, str]:
        branch, name = self.auto_paths(d)
        return self._prepare_detached("auto", d, branch, self.worktree_of(name))

    def commit_ledger(self, req: dict) -> dict:
        """A green make ci on a clean tree: commit the metrics row it wrote, alone, and push it to the release
        branch (never main). Livraison wants it as the head, on a parent with a green full run. Push refused
        (the release moved): the commit is undone, the run stays green."""
        wt, sha, branch = Path(req["worktree"]), req["sha"], req["branch"]
        if not branch.startswith("release/"):
            return {"ledger_commit": None, "reason": f"{branch} is not a release branch: no ledger commit"}
        if self._out(wt, "rev-parse", "HEAD") != sha or self.is_dirty(wt):
            return {"ledger_commit": None, "reason": f"{wt} moved or changed during the run: request again"}
        if not self._out(wt, "status", "--porcelain", "--", _METRICS):
            return {"ledger_commit": None, "reason": f"make ci left {_METRICS} unchanged (no row written, see output_log)"}
        p = self._write_git(wt, "commit", "-q", "-m", f"chore(metrics): make ci {sha[:8]} green, ledger row for {req['release']}", "--", _METRICS)
        if p.returncode:
            return {"ledger_commit": None, "reason": f"ledger commit failed: {(p.stdout + p.stderr).strip()[-800:]}"}
        new = self._out(wt, "rev-parse", "HEAD")
        p = self._write_git(wt, "push", "-q", "origin", f"HEAD:refs/heads/{branch}")
        if p.returncode:
            self._write_git(wt, "reset", "-q", "--keep", sha)
            return {"ledger_commit": None, "reason": f"push to {branch} refused ({p.stderr.strip()[-400:]}): "
                                                     "ledger commit undone; request again on the new head"}
        self._log(f"{req['id']}: ledger row {new[:8]} pushed to {branch}")
        return {"ledger_commit": new}
