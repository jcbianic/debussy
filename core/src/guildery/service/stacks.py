"""stacks: one live product stack per open release/* branch, reachable from the Director's machine, so he tests a release without
asking for captures (Director 2026-09-26/27). `Portal` (service/stack_portal) logs him in and switches releases; bin/stack is
the command of this.

  up(release)    deploy <release> at its origin tip: worktree, dependencies, database (migrate; a fresh DB gets the demo seeds),
                 frontend build, restart. The previous build keeps serving until the new one is ready. A no-op when already
                 current. Runs as a transient service of the user manager (never in its starter's process tree: its
                 environment is the Guildery's whoever starts it); the caller still gets its output and exit code.
  down(release)  stop it (keeps worktree, DB, build)
  rm(release)    stop it and drop its worktree, DB and state
  refresh()      the tick's hook: deploy a release never deployed; redeploy a stack whose branch moved only when wanted (`want`) or
                 when the release's final make ci is asked on its head (bin/verify release: queued, running or answered), else it
                 keeps serving its last build (one background job, one build at a time); remove stacks whose release was merged
                 to main or whose branch is gone
  want(release)  ask for its redeploy at the next refresh: the marker runtime/stacks/<slug>/want (dated), dropped when that deploy
                 ends, up or failed
  run(slug)      the unit's own command: backend and frontend in the foreground, until one of them dies (the unit fails and
                 systemd restarts both)

Each verb answers a `Result` (the exit code, what the command prints, what it says on stderr). The git checkout of the product
is `git`, GitHub is `github`, flocks are `store`'s, systemctl is `host` (`is_active`, `restart`) and `run`, every other program
(systemd-run, uv, yarn, psql, nice, node) is `run`: `run(argv, cwd=, env=, log=, capture=) -> Answer`. The health of a started
stack is `health(url, strict) -> bool`; `tell` is a line to the Director; `sleep` and `monotonic` are injected.
"""
from __future__ import annotations

import os
import secrets
import shutil
import string
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable, Iterable, Mapping

from guildery.repository import command
from guildery.repository.git import Git, GitError
from guildery.repository.github import GhCli, Github, GithubError
from guildery.repository.host import Host, for_platform, stack_unit
from guildery.repository.settings import Settings
from guildery.repository.state_store import StateStore
from guildery.service.notify import Notify
from guildery.service._stack_layout import Config, Layout, read_env, release_of, slug_of

ALNUM = string.ascii_letters + string.digits
HEALTH_WAIT_S = 120


@dataclass(frozen=True)
class Result:
    code: int = 0
    out: str = ""
    err: str = ""


class _Failed(Exception):
    """A deploy step that failed (its name is the message)."""


class _Die(Exception):
    """`stack: <message>` on stderr, exit 1."""


def probe(url: str, strict: bool) -> bool:
    """Does `url` answer within 3 s? `strict`: with a status below 400 (curl -f); else with anything at all."""
    import http.client
    from urllib.parse import urlsplit
    u = urlsplit(url)
    try:
        conn = http.client.HTTPConnection(u.hostname, u.port, timeout=3)
        conn.request("GET", u.path or "/")
        status = conn.getresponse().status
        conn.close()
    except (OSError, http.client.HTTPException):
        return False
    return status < 400 or not strict


class Stacks:
    @classmethod
    def open(cls, home: "Path | str", environ: "Mapping[str, str] | None" = None) -> "Stacks":
        """The real thing for this home (`home`: the code tree, the state is GUILDERY_HOME's)."""
        settings = Settings.load(home, environ)
        c = Config.of(home, settings)
        return cls(c, git=Git(c.product_dir), github=GhCli(c.product_repo), store=StateStore(c.home), host=for_platform(c.home),
                   run=command.run, tell=Notify.open(home, environ).send, health=probe, supervise=command.race, environ=environ)

    def __init__(self, config: Config, *, git: Git, github: Github, store: StateStore, host: Host, run: Callable,
                 tell: Callable[[str], None], health: Callable[[str], bool], supervise: Callable[..., int],
                 clock: Callable[[], datetime] = datetime.now, sleep: Callable[[float], None] = time.sleep,
                 pid: int | None = None, environ: Mapping[str, str] | None = None, cgroup: Callable[[], str] | None = None,
                 git_at: Callable[[Path], Git] = Git):
        self._c, self._git, self._github, self._store, self._host = config, git, github, store, host
        self._run, self._tell, self._health, self._supervise = run, tell, health, supervise
        self._sleep, self._pid = sleep, os.getpid() if pid is None else pid
        self._env = os.environ if environ is None else environ
        self._cgroup, self._git_at = cgroup or _proc_cgroup, git_at   # git_at(worktree): the Git of a stack's own worktree
        self._l = Layout(config, store, run, clock)

    # ------------------------------------------------------------------ up

    def up(self, release: str) -> Result:
        rel = release_of(release)
        if not rel:
            return Result(1, err="stack: release required\n")
        if (job := self._own_unit("up", rel)) is not None:
            return job
        try:
            return self._up(rel)
        except _Die as e:
            return Result(1, err=f"stack: {e}\n")

    def _own_unit(self, *cmd: str) -> "Result | None":
        """Re-run this command as a transient service (guildery-stack-<command>-<pid>) and wait for it: None when already in one
        (its cgroup, or GUILDERY_STACK_UNIT, which the units started here carry)."""
        if "/guildery-stack-" in self._cgroup() or "/guildery-stack@" in self._cgroup() or self._env.get("GUILDERY_STACK_UNIT"):
            return None
        unit = f"guildery-stack-{cmd[0]}-{self._pid}"
        a = self._run(["systemd-run", "--user", "--quiet", "--collect", "--wait", "--pipe", f"--unit={unit}",
                       f"--setenv=GUILDERY_HOME={self._c.home}", f"--setenv=GUILDERY_STACK_UNIT={unit}",
                       str(self._c.code / "bin/stack"), *cmd], capture=False)
        return Result(a.code)

    def _up(self, rel: str) -> Result:
        l, c = self._l, self._c
        d = l.dir_of(rel)
        self._ensure_env(rel, d)
        env = read_env(d)
        with self._store.lock(d / "lock", wait=False) as held:
            if not held:
                raise _Die(f"{rel}: a deploy is already running")
            with self._store.lock(c.stacks / "build.lock"):   # one build at a time on this host
                started = time.time()
                try:
                    return self._deploy(rel, d, env)
                finally:
                    self._want_done(d, started)

    def _deploy(self, rel: str, d: Path, env: "dict[str, str]") -> Result:
        l, c = self._l, self._c
        branch, wt = env["BRANCH"], Path(env["WORKTREE"])
        try:
            self._git.fetch(branch)
        except GitError:
            raise _Die(f"{rel}: no branch {branch} on origin")
        sha = self._git.read("rev-parse", f"origin/{branch}")
        if l.text(d / "deployed") == sha and self._host.is_active(stack_unit(rel)):
            return Result(out=f"{rel}: already at {sha[:8]}\n")
        (d / "attempted").write_text(sha + "\n")
        out = d / "deploy.log"
        out.write_text("")

        def step(msg: str) -> None:
            l.set_status(d, "building", msg)
            with open(out, "a") as f:
                f.write(f"== {msg}\n")

        def sh(argv: list, cwd: "Path | None" = None, extra: "Mapping[str, str] | None" = None) -> bool:
            return self._run(argv, cwd=str(cwd) if cwd else None, env={**os.environ, **(extra or {})}, log=out).code == 0

        try:
            step(f"checkout {sha[:8]}")
            try:
                self._git.worktree(wt, sha, scrub=True)
            except GitError as e:
                self._append(out, str(e))
                raise _Failed("checkout")

            step("dependencies")
            if not sh(["uv", "sync", "-q"], wt / "backend"):
                raise _Failed("backend dependencies")
            if not sh(["yarn", "install", "--frozen-lockfile", "--ignore-engines", "--silent"], wt / "frontend"):
                raise _Failed("frontend dependencies")

            step("database")
            db, fresh = env["DB"], False
            if not self._db_exists(db):
                if not (self._psql(f"CREATE DATABASE {db}", log=out) and self._psql('CREATE EXTENSION IF NOT EXISTS "uuid-ossp"', db, log=out)):
                    raise _Failed("create database")
                fresh = True
            if not self._migrate(env, wt, out):
                if fresh:
                    raise _Failed("migrations")
                # A disposable review DB: when the branch's migration history no longer matches it (rebased/rewritten
                # migrations), start over from scratch.
                self._append(out, "== migrations don't apply to the existing DB: recreating it")
                if not (self._psql(f"DROP DATABASE IF EXISTS {db} WITH (FORCE)", log=out) and self._psql(f"CREATE DATABASE {db}", log=out)
                        and self._psql('CREATE EXTENSION IF NOT EXISTS "uuid-ossp"', db, log=out)):
                    raise _Failed("recreate database")
                fresh = True
                if not self._migrate(env, wt, out):
                    raise _Failed("migrations")
            if fresh:
                step("demo seeds")
                self._seed(env, wt, d, out)

            step("frontend build")
            # NUXT_PUBLIC_PREVIEW_STACK_*: read at build time by nuxt.config.ts (product #2011); the badge shows only with a
            # branch and NUXT_PUBLIC_ENV != production.
            build_env = {"NODE_OPTIONS": "--max-old-space-size=8192", "LOCAL_API_PROXY": "1", "NUXT_PUBLIC_API_BASE": "/api/v1",
                         "E2E_BACKEND_URL": f"http://127.0.0.1:{env['BE_PORT']}", "NUXT_PUBLIC_PREVIEW_STACK_BRANCH": branch,
                         "NUXT_PUBLIC_PREVIEW_STACK_COMMIT": sha[:7], "NUXT_PUBLIC_PREVIEW_STACK_CHECKLIST": self._checklist(d),
                         "NUXT_PUBLIC_ENV": "dev", "NUXT_PUBLIC_APP_ENV": "development"}
            if not sh(["nice", "-n", "10", "yarn", "build"], wt / "frontend", build_env):
                raise _Failed("frontend build")
            # Serve a copy: the next build wipes frontend/.output while this one runs.
            shutil.rmtree(d / "output.next", ignore_errors=True)
            try:
                shutil.copytree(wt / "frontend/.output", d / "output.next", symlinks=True)
            except OSError:
                raise _Failed("frontend build")

            step("restart")
            shutil.rmtree(d / "output.prev", ignore_errors=True)
            if (d / "output").is_dir():
                (d / "output").rename(d / "output.prev")
            (d / "output.next").rename(d / "output")
            (d / "deployed").write_text(sha + "\n")
            self._host.restart(stack_unit(rel))
            waited = 0
            while not (self._health(f"http://127.0.0.1:{env['BE_PORT']}/health", True) and self._health(f"http://127.0.0.1:{env['FE_PORT']}/", False)):
                self._sleep(2)
                waited += 2
                if waited >= HEALTH_WAIT_S:
                    raise _Failed(f"start (see {d}/run.log)")
            shutil.rmtree(d / "output.prev", ignore_errors=True)
        except _Failed as e:
            prev = l.text(d / "deployed")
            l.set_status(d, "failed", f"{e} ({sha[:8]})")
            l.log(f"{rel}: deploy {sha[:8]} failed at {e}")
            self._notify(f'Live stack {rel}: deploying {sha[:8]} failed at "{e}". {"Still serving " + prev[:8] + "." if prev else ""} Log: {out}')
            return Result(1)
        subject = self._git_at(wt).read("log", "-1", "--format=%s")
        l.set_status(d, "up", f"{sha[:8]} {subject}")
        l.log(f"{rel}: up at {sha[:8]}")
        self._notify(f"Live stack {rel} is up at {sha[:8]} ({subject}). Open it from the portal: {l.url()}")
        return Result(out=f"{rel}: up at {sha[:8]} — http://{l.host()}:{env['FE_PORT']} (log in via {l.url()})\n")

    # --------------------------------------------------------------- down, rm

    def down(self, release: str) -> Result:
        rel = release_of(release)
        if not rel:
            return Result(1, err="stack: release required\n")
        self._run(["systemctl", "--user", "stop", stack_unit(rel)])
        d = self._l.dir_of(rel)
        if d.is_dir():
            self._l.set_status(d, "stopped")
        return Result(out=f"{rel}: stopped\n")

    def rm(self, release: str) -> Result:
        rel = release_of(release)
        if not rel:
            return Result(1, err="stack: release required\n")
        d = self._l.dir_of(rel)
        if not (d / "env").is_file():
            return Result(1, err=f"stack: {rel}: no stack\n")
        self.down(rel)
        env = read_env(d)
        wt = Path(env.get("WORKTREE", ""))
        try:
            if env.get("WORKTREE") and wt.is_dir():
                self._git.worktree(wt, None)
        except GitError as e:
            return Result(1, err=f"{e}\n")
        if not self._psql(f"DROP DATABASE IF EXISTS {env.get('DB', '')} WITH (FORCE)"):
            return Result(1, err=f"stack: {rel}: dropping its database failed\n")
        shutil.rmtree(d, ignore_errors=True)
        self._l.log(f"{rel}: removed")
        return Result(out=f"{rel}: removed\n")

    # ---------------------------------------------------------------- refresh

    def refresh(self) -> Result:
        l, c = self._l, self._c
        c.stacks.mkdir(parents=True, exist_ok=True)
        open_ = self._open_releases()
        # Merged or deleted releases: their stack goes.
        for d in l.stack_dirs():
            rel = read_env(d).get("RELEASE", "")
            if rel in open_:
                continue
            if self.rm(rel).code == 0:
                self._notify(f"Live stack {rel} removed: the release is merged or its branch is gone.")
        # Never-deployed releases (their live-<release> worktree and its dependencies also serve the demo videos), and stacks
        # behind their branch when wanted (stack want) or when the release's final make ci is asked on the branch tip: one
        # background job deploys them in turn. Any other stack behind keeps serving its last build. A failed commit is retried
        # only once the branch moves again.
        stale = []
        for rel in open_:
            d = l.dir_of(rel)
            sha = self._git.read("rev-parse", f"origin/release/{rel}")
            if l.text(d / "deployed") == sha:
                (d / "want").unlink(missing_ok=True)
                continue
            if l.text(d / "attempted") == sha and l.field(d, "status") == "failed":
                continue
            if _filled(d / "deployed") and not (d / "want").exists() and not self._final_ci_asked(rel, sha):
                continue
            stale.append(rel)
        if not stale:
            return Result()
        with self._store.lock(c.stacks / "build.lock", wait=False) as free:
            if not free:
                return Result()   # a deploy is running; next tick
        l.log(f"refresh: deploying {' '.join(stale)}")
        # A transient service, as _own_unit's, not waited for: the tick goes on; its output to stack.log.
        unit = f"guildery-stack-refresh-{self._pid}"
        log = c.logs / "stack.log"
        a = self._run(["systemd-run", "--user", "--quiet", "--collect", f"--unit={unit}", f"--setenv=GUILDERY_HOME={c.home}",
                       f"--setenv=GUILDERY_STACK_UNIT={unit}", "-p", f"StandardOutput=append:{log}", "-p", f"StandardError=append:{log}",
                       "bash", "-c", 'for r in "${@:2}"; do "$1" up "$r" || true; done', "_", str(c.code / "bin/stack"), *stale],
                      log=log)
        if a.code:
            l.log("refresh: the deploy job did not start (systemd-run), next tick")
        return Result()

    def _open_releases(self) -> "list[str]":
        """Open releases: remote release/* branches not yet merged to main, by ancestry or by a merged release PR (squash merges
        leave no ancestry)."""
        try:
            self._git.fetch("main", "+refs/heads/release/*:refs/remotes/origin/release/*", prune=True)
        except GitError:
            pass   # the refs as they are: the next tick fetches again
        # A release just cut, with nothing merged into it yet, is an ancestor of main too: ancestry means merged only once its
        # milestone is no longer open (gh unavailable: keep it).
        try:
            milestones = {m.get("title") for m in self._github.api(f"repos/{self._c.product_repo}/milestones?state=open&per_page=100") or []}
        except GithubError:
            milestones = None
        out = []
        for ref in self._git.read("for-each-ref", "--format=%(refname:short)", "refs/remotes/origin/release/").splitlines():
            v = release_of(ref)
            try:
                self._git.read("merge-base", "--is-ancestor", ref, "origin/main")
                if milestones is not None and v not in milestones:
                    continue
            except GitError:
                pass
            try:
                if self._github.prs(base="main", head=ref.removeprefix("origin/"), state="merged", fields="number", limit=1):
                    continue
            except GithubError:
                pass
            out.append(v)
        return out

    def _final_ci_asked(self, release: str, sha: str) -> bool:
        """The release's final make ci (bin/verify release) asked on <sha>: its request queued, its run in the slot, or its
        answer (<ns>-release-<x.y.z>-<sha8>.json)."""
        v, tail = self._c.runtime / "verify", f"-release-{release}-{sha[:8]}.json"
        for sub in ("queue", "results"):
            try:
                if any(p.name.endswith(tail) for p in (v / sub).iterdir()):
                    return True
            except OSError:
                pass
        cur = self._store.read(v / "current.json")
        return isinstance(cur, dict) and cur.get("release") == release and cur.get("sha") == sha

    # ------------------------------------------------------------------- want

    def want(self, release: str) -> Result:
        rel = release_of(release)
        l = self._l
        d = l.dir_of(rel)
        if not (d / "env").is_file():
            return Result(1, err=f"stack: {rel}: no stack yet (refresh deploys an open release on its own)\n")
        try:
            self._git.fetch(f"release/{rel}")
        except GitError:
            return Result(1, err=f"stack: {rel}: no branch release/{rel} on origin\n")
        sha = self._git.read("rev-parse", f"origin/release/{rel}")
        if l.text(d / "deployed") == sha:
            return Result(out=f"{rel}: already at {sha[:8]}\n")
        if l.text(d / "attempted") == sha and l.field(d, "status") == "failed":
            return Result(1, err=f"stack: {rel}: deploying {sha[:8]} failed (see {d}/deploy.log); retried once the branch moves\n")
        (d / "want").write_text(l.now() + "\n")
        l.log(f"{rel}: wanted at {sha[:8]}")
        return Result(out=f"{rel}: wanted; the next refresh deploys {sha[:8]}\n")

    # -------------------------------------------------------------------- run

    def run(self, slug: str) -> Result:
        """ExecStart of guildery-stack@<slug>.service."""
        c = self._c
        d = c.stacks / slug
        if not (d / "env").is_file() or not (d / "output").is_dir():
            return Result(1, err=f"stack: {slug}: not deployed (bin/stack up <release>)\n")
        env = read_env(d)
        wt = Path(env["WORKTREE"])
        with open(d / "run.log", "a") as f:
            f.write(f"== {self._l.now()} start {self._l.text(d / 'deployed')[:8]}\n")
        backend = {**os.environ, **self._backend_env(env)}
        frontend = {**os.environ, "NITRO_HOST": c.bind, "NITRO_PORT": env["FE_PORT"], "PORT": env["FE_PORT"],
                    "NUXT_PUBLIC_ENV": "dev", "NUXT_PUBLIC_APP_ENV": "development"}
        return Result(self._supervise([
            {"argv": ["uv", "run", "--no-sync", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", env["BE_PORT"]],
             "cwd": str(wt / "backend"), "env": backend},
            {"argv": ["node", "server/index.mjs"], "cwd": str(d / "output"), "env": frontend}], log=d / "run.log"))

    # --------------------------------------------------------------- internals

    def _ensure_env(self, rel: str, d: Path) -> None:
        """Per-stack settings, allocated once: ports, DB, secrets."""
        if (d / "env").is_file():
            return
        c = self._c
        d.mkdir(parents=True, exist_ok=True)
        used = {int(e["INDEX"]) for p in c.stacks.glob("*/env") if (e := read_env(p.parent)).get("INDEX", "").isdigit()}
        n = next(i for i in range(len(used) + 1) if i not in used)
        rnd = lambda: "".join(secrets.choice(ALNUM) for _ in range(40))   # noqa: E731
        text = (f"RELEASE={rel}\nBRANCH=release/{rel}\nINDEX={n}\nFE_PORT={c.fe_base + n}\nBE_PORT={c.be_base + n}\n"
                f"DB=live_{slug_of(rel).replace('-', '_')}\nWORKTREE={c.product_dir}/.claude/worktrees/live-{slug_of(rel)}\n"
                f"SECRET_KEY={rnd()}\nDEBUG_SECRET={rnd()}\n")
        self._store.write(d / "env", text, private=True)

    def _backend_env(self, env: "dict[str, str]") -> "dict[str, str]":
        """Settings every backend process of a stack gets. Real third-party keys (AI, Stripe test, Google) come from the Director's
        backend/.env; everything that makes this stack its own is overridden inline (env beats the dotenv file)."""
        fe = f"http://{self._l.host()}:{env['FE_PORT']}"
        return {"INKLYNE_ENV_FILE": f"{self._c.product_dir}/backend/.env", "ENV": "local",
                "DATABASE_URL": f"{self._c.pg}/{env['DB']}", "SECRET_KEY": env["SECRET_KEY"], "DEBUG_ENDPOINT_SECRET": env["DEBUG_SECRET"],
                "FRONTEND_URL": fe, "BACKEND_CORS_ORIGINS": f"{fe},http://localhost:{env['FE_PORT']}",
                "DB_POOL_SIZE": "10", "DB_MAX_OVERFLOW": "5"}

    def _psql(self, sql: str, db: str = "postgres", log: "Path | None" = None) -> bool:
        a = self._run(["psql", f"{self._c.pg}/{db}", "-v", "ON_ERROR_STOP=1", "-qtAc", sql], log=log)
        return a.code == 0

    def _db_exists(self, db: str) -> bool:
        a = self._run(["psql", f"{self._c.pg}/postgres", "-v", "ON_ERROR_STOP=1", "-qtAc", f"SELECT 1 FROM pg_database WHERE datname='{db}'"])
        return a.code == 0 and a.out.strip() == "1"

    def _migrate(self, env: "dict[str, str]", wt: Path, out: Path) -> bool:
        return self._run(["uv", "run", "alembic", "upgrade", "head"], cwd=str(wt / "backend"),
                         env={**os.environ, **self._backend_env(env)}, log=out).code == 0

    def _seed(self, env: "dict[str, str]", wt: Path, d: Path, out: Path) -> None:
        """Demo data so a fresh stack has something to review. Best effort: each demo that seeds records its owner in <dir>/personas,
        the logins the portal offers."""
        e = {**os.environ, **self._backend_env(env)}
        cwd = str(wt / "backend")
        if self._run(["uv", "run", "python", "-m", "scripts.seeds"], cwd=cwd, env=e, log=out).code:
            self._append(out, "seed: base seeds failed")
        personas = []
        for demo in ("app", "journal"):
            for lang in ("fr", "en"):
                if self._run(["uv", "run", "python", "-m", f"scripts.seed_{demo}_demo", "--lang", lang], cwd=cwd, env=e, log=out).code == 0:
                    personas.append(f"{demo}-{lang}|demo-{demo}-{lang}@{self._c.demo_domain}|{demo.capitalize()} demo {lang}")
                else:
                    self._append(out, f"seed: {demo} demo ({lang}) failed")
        (d / "personas").write_text("".join(p + "\n" for p in personas))

    def _checklist(self, d: Path) -> str:
        """The QA checklist the preview-stack badge lists ([{label,path}], paths start with "/"): the stack's own checklist.json when it is a
        JSON array, else []. Nothing generates that file yet; the build drops malformed entries."""
        import json
        try:
            doc = json.loads((d / "checklist.json").read_text())
        except (OSError, ValueError):
            return "[]"
        return json.dumps(doc, separators=(",", ":"), ensure_ascii=False) if isinstance(doc, list) else "[]"

    def _want_done(self, d: Path, started: float) -> None:
        """The Director's want is answered by the deploy that started after it: dropped when that one ends (up, failed or already
        current), kept when it was written during an older deploy."""
        try:
            if int((d / "want").stat().st_mtime) <= int(started):
                (d / "want").unlink()
        except OSError:
            pass

    def _notify(self, text: str) -> None:
        try:
            self._tell(f"---\nping: false\n---\n{text}")
        except Exception:   # a notice never fails a deploy
            pass

    @staticmethod
    def _append(path: Path, line: str) -> None:
        with open(path, "a") as f:
            f.write(line + "\n")


def _filled(p: Path) -> bool:
    try:
        return p.stat().st_size > 0
    except OSError:
        return False


def _proc_cgroup() -> str:
    try:
        return Path("/proc/self/cgroup").read_text()
    except OSError:
        return ""
