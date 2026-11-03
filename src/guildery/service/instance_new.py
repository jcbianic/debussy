"""instance_new: a new instance of the engine in one command, and its check (proposal 2026-10-05-d27, operating/instances.md §§ 1-3;
the fork model, declared superseded by Roots, kept while the tests and the Installation page still use it). Run by the Director
from the Guildery's home or a clone of it: the clone is made of the tree `src` (its HEAD commit, the branch named main in the instance).

  create(dir, spec)   1. git clone into `dir` (absent or empty), the source remote named `upstream` and pointed at the source's own
                      upstream, else its origin, else its path; its push URL `no-push`; no origin. 2-6, below. 7. on macOS, the tick and
                      the console installed as launchd agents (bin/launchd install, from `dir`): a failure is said, never fatal.
  adopt(spec)         steps 2 to 7 on the home `src` itself, no clone (the console's Installation page runs it in a fresh clone). With no
                      `upstream` and an `origin` that is the source (HEAD on one of its branches), origin is renamed `upstream`, its push
                      URL `no-push`. Refused on an installed home (the console's marker: instance/instance.conf, or a line in
                      memory/log/events/ other than the page's own install.* events) and on uncommitted changes.
  check(dir)          1. <dir>/bin/doctor, if there is one; 2. <dir>/bin/test (INSTANCE_NEW_CHECK=1); 3. one real bin/tick in a scratch copy
                      of <dir> (its committed tree plus the uncommitted and untracked files, its instance/, a fresh runtime), with shims
                      gh, omp, claude, curl, systemctl and notify first in PATH: each logs its call and fails (no network). Every logged
                      call is listed; the ones naming inklyne (any case) fail the check.

  2. git config merge.ours.driver true, and a .gitattributes declaring merge=ours what the instance owns; 3. instance/, a git repository
  of its own the engine ignores: instance.conf and operating/routines.json with no objective; 4. --depts: instance/departments/roster.json
  and operating/workflows.json cut to those; 5. operating/pipeline.json with release_steps [] and operating/NO_BUILD; 6. one commit
  « instance <Name> » in the engine's clone and one in instance/; nothing pushed.

Each verb answers a `Result` (exit code, stdout, stderr); the rules of the values are `domain.instance`'s. Everything it runs is `run(argv,
cwd=, env=, timeout=) -> Answer` (git, bin/launchd, bin/doctor, bin/test, bin/tick, pgrep): a test gives its own.
"""
from __future__ import annotations

import json
import os
import shutil
import tempfile
import time
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Callable, Mapping

from guildery.domain import instance as rules
from guildery.repository import command


@dataclass(frozen=True)
class Spec:
    """What the Director asks for: the instance's `name`, the product's GitHub `repo` and checkout `product_dir` (both optional), the
    `depts` it keeps ("" : all, as upstream)."""
    name: str
    repo: str = ""
    product_dir: str = ""
    depts: str = ""


@dataclass(frozen=True)
class Result:
    code: int = 0
    out: str = ""
    err: str = ""


class Refused(Exception):
    """`instance-new: <message>` on stderr; `code` is the exit code (2: usage or invalid, 1: a step failed)."""

    def __init__(self, message: str, code: int = 1):
        super().__init__(message)
        self.code = code


SHIMS = ("gh", "omp", "claude", "curl", "systemctl", "notify")


class InstanceNew:
    def __init__(self, src: Path | str, *, run: Callable = command.run, environ: Mapping[str, str] | None = None,
                 sleep: Callable[[float], None] = time.sleep, clock: Callable[[], float] = time.time):
        self._src, self._run = Path(src), run
        self._env = os.environ if environ is None else environ
        self._sleep, self._clock = sleep, clock

    # ---------------------------------------------------------------- create / adopt

    def create(self, directory: str, spec: Spec, *, cwd: str = ".") -> Result:
        try:
            keep, pdir = self._checked(spec, cwd)
            d = Path(directory)
            if d.exists() and any(d.iterdir()):
                raise Refused(f"{directory} exists and is not empty", 2)
            url = self._git(self._src, "remote", "get-url", "upstream", check=False) or \
                self._git(self._src, "remote", "get-url", "origin", check=False) or str(self._src)
            self._git(None, "clone", "-q", "-o", "upstream", str(self._src), directory)
            d = d.resolve()
            self._git(d, "checkout", "-q", "-B", "main")
            self._git(d, "remote", "set-url", "upstream", url)
            self._git(d, "remote", "set-url", "--push", "upstream", "no-push")
            self._configure(d, spec, keep, pdir)
            out = f"instance {spec.name}: {d} (commit {self._git(d, 'rev-parse', '--short', 'HEAD')}; upstream {url}, push off; no origin)\n"
            out += self._services(d) + f"next: bin/instance-new --check {d}\n"
            return Result(out=out)
        except Refused as e:
            return Result(e.code, err=f"instance-new: {e}\n")

    def adopt(self, spec: Spec, *, cwd: str = ".") -> Result:
        try:
            keep, pdir = self._checked(spec, cwd)
            d, how = self._src, "remotes unchanged"
            if self._installed(d):
                raise Refused(f"{d} is already installed (instance/instance.conf, or events in memory/log/events/)")
            status = self._git(d, "status", "--porcelain", check=None)
            if status is None:
                raise Refused(f"{d}: git status failed")
            if status:
                raise Refused(f"{d} has uncommitted changes: commit or stash them first")
            # The commit at the end needs an identity: without one, fail before a file is written.
            if self._git(d, "var", "GIT_COMMITTER_IDENT", check=None) is None:
                raise Refused("git has no identity: git config --global user.name …, user.email …")
            if (self._git(d, "remote", "get-url", "upstream", check=None) is None
                    and self._git(d, "remote", "get-url", "origin", check=None) is not None
                    and self._git(d, "for-each-ref", "--contains", "HEAD", "refs/remotes/origin/")):
                self._git(d, "remote", "rename", "origin", "upstream")
                self._git(d, "remote", "set-url", "--push", "upstream", "no-push")
                how = "origin renamed upstream, push off; no origin"
            self._configure(d, spec, keep, pdir)
            out = f"instance {spec.name}: {d} (commit {self._git(d, 'rev-parse', '--short', 'HEAD')}; {how})\n"
            out += self._services(d) + f"next: bin/instance-new --check {d}\n"
            return Result(out=out)
        except Refused as e:
            return Result(e.code, err=f"instance-new: {e}\n")

    def _checked(self, spec: Spec, cwd: str) -> "tuple[list[str], str]":
        """The options checked (`Refused` code 2): the keep list of --depts and the product dir made absolute."""
        try:
            rules.plain("--name", spec.name)
            rules.check_repo(spec.repo)
            pdir = ""
            if spec.product_dir:
                pdir = spec.product_dir if spec.product_dir.startswith("/") else f"{Path(cwd).resolve()}/{spec.product_dir}"
                rules.plain("--product-dir", pdir)
            keep = rules.keep_departments(spec.depts, json.loads((self._src / "departments/roster.json").read_text()))
        except rules.Invalid as e:
            raise Refused(str(e), 2)
        return keep, pdir

    @staticmethod
    def _installed(d: Path) -> bool:
        """As bin/console's installed() sees it: an instance/instance.conf (else one at the root of a home without instance/), or a line in
        memory/log/events/ that is not an install.* event (those the Installation page writes before the configuration)."""
        if (d / "instance/instance.conf").exists() or (d / "instance.conf").exists():
            return True
        for f in sorted((d / "memory/log/events").rglob("*")):
            if f.is_file():
                try:
                    if any('"kind": "install.' not in line for line in f.read_text(errors="replace").split("\n")[:-1]):
                        return True
                except OSError:
                    pass
        return False

    def _services(self, d: Path) -> str:
        """Step 7, macOS: the tick and the console as launchd agents (bin/launchd), from the new home; without the tick nothing runs by
        itself. A failure is said, never fatal: the instance is made, `bin/launchd install` from it does it again."""
        launchd = d / "bin/launchd"
        if not (launchd.is_file() and os.access(launchd, os.X_OK)):
            return ""
        a = self._run([str(launchd), "install"], env={k: v for k, v in self._env.items() if k != "GUILDERY_HOME"})
        out = "".join(f"services: {line}\n" for line in a.text.splitlines())
        return out if a.code == 0 else out + f"services: bin/launchd failed: run {d}/bin/launchd install\n"

    def _configure(self, d: Path, spec: Spec, keep: "list[str]", pdir: str) -> None:
        """Steps 2 to 6 in the home `d`."""
        self._git(d, "config", "merge.ours.driver", "true")
        (d / ".gitattributes").write_text(rules.GITATTRIBUTES)
        inst = d / "instance"
        (inst / "operating").mkdir(parents=True, exist_ok=True)
        (inst / "instance.conf").write_text(rules.instance_conf(spec.name, spec.repo, pdir))
        # No auto objective: the instance's own, from Réglages › Routines.
        routines = json.loads((d / "operating/routines.json").read_text())
        (inst / "operating/routines.json").write_text(
            json.dumps({"about": routines.get("about"), "routines": []}, indent=2, ensure_ascii=False) + "\n")
        if keep:
            (inst / "departments").mkdir(parents=True, exist_ok=True)
            roster = json.loads((d / "departments/roster.json").read_text())
            (inst / "departments/roster.json").write_text(rules.layout(rules.cut_roster(roster, keep)))
            wf = json.loads((d / "operating/workflows.json").read_text())
            (d / "operating/workflows.json").write_text(rules.layout(rules.cut_workflows(wf, keep)))
        pipeline = json.loads((d / "operating/pipeline.json").read_text())
        (d / "operating/pipeline.json").write_text(rules.layout({**pipeline, "release_steps": []}))
        (d / "operating/NO_BUILD").write_text("chantiers off by bin/instance-new: no release circuit yet (operating/instances.md § 6)\n")
        self._git(d, "add", "-A")
        self._git(d, "commit", "-q", "-m", f"instance {spec.name}")
        self._git(inst, "init", "-q", "-b", "main")
        self._git(inst, "add", "-A")
        self._git(inst, "commit", "-q", "-m", f"instance {spec.name}")

    def _git(self, cwd: "Path | None", *args: str, check: "bool | None" = True) -> "str | None":
        """git in `cwd` (None: where this runs): its stdout stripped. `check` True: a failure refuses (git's own words); None: None on a
        failure; False: "" on one."""
        a = self._run(["git", *(["-C", str(cwd)] if cwd else []), *args])
        if a.code == 0:
            return a.out.strip()
        if check:
            raise Refused(a.err.strip() or f"git {args[0]} failed")
        return None if check is None else ""

    # ------------------------------------------------------------------------ check

    def check(self, directory: str) -> Result:
        d = Path(directory)
        try:
            d = d.resolve(strict=True)
        except OSError:
            return Result(2, err=f"instance-new: {directory}: no such directory\n")
        if not (d / "bin/tick").exists() or not os.access(d / "bin/tick", os.X_OK) or not (d / "guildery.conf").is_file():
            return Result(2, err=f"instance-new: {d}: not an instance (no bin/tick, guildery.conf)\n")
        limit = int(self._env.get("INSTANCE_CHECK_TIMEOUT_S") or 180)
        failed: "list[str]" = []
        lines: "list[str]" = []
        indent = lambda text, n=None: [f"    {l}" for l in (text.splitlines()[-n:] if n else text.splitlines())]   # noqa: E731
        tmp = Path(tempfile.mkdtemp(prefix="instance-check.", dir=self._env.get("TMPDIR") or "/tmp"))
        try:
            clean = {k: v for k, v in self._env.items() if k != "GUILDERY_HOME"}
            # 1. doctor
            if (d / "bin/doctor").is_file() and os.access(d / "bin/doctor", os.X_OK):
                a = self._run([str(d / "bin/doctor")], env=clean)
                if a.code == 0:
                    lines.append("doctor: ok")
                else:
                    lines += [f"doctor: exit {a.code}", *indent(a.text)]
                    failed.append("doctor")
            else:
                lines.append("doctor: none in this instance, skipped")
            # 2. bin/test (INSTANCE_CHECK_SKIP_TEST=1: not run, for the engine's own test of this check, which would otherwise run the
            #    whole suite inside the suite)
            if self._env.get("INSTANCE_CHECK_SKIP_TEST"):
                lines.append("test: skipped (INSTANCE_CHECK_SKIP_TEST)")
            else:
                a = self._run([str(d / "bin/test")], env={**self._env, "INSTANCE_NEW_CHECK": "1"})
                if a.code == 0:
                    ran = next((l for l in a.text.splitlines() if l.startswith("Ran ")), "?")
                    lines.append(f"test: ok ({ran})")
                else:
                    lines += [f"test: exit {a.code}", *indent(a.text, 40)]
                    failed.append("test")
            # 3. one tick in a scratch copy, shims first in PATH
            home, shims, calls = tmp / "home", tmp / "shims", tmp / "calls.log"
            self._git(tmp, "clone", "-q", "--shared", str(d), str(home))
            for rel in filter(None, (self._git(d, "ls-files", "-z", "-m", "-o", "--exclude-standard", check=True) or "").split("\0")):
                if (d / rel).exists():
                    (home / rel).parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(d / rel, home / rel)
                else:
                    (home / rel).unlink(missing_ok=True)
            if (d / "instance").is_dir():
                shutil.copytree(d / "instance", home / "instance", symlinks=True, dirs_exist_ok=True)   # its configuration, ignored by the engine's git
            shims.mkdir()
            calls.write_text("")
            # A fresh quota reading, on pace: the tick runs every step (no reading is quota unknown, which stops it at step 4 before any
            # gh call).
            (home / "runtime").mkdir(parents=True, exist_ok=True)
            now = int(self._clock())
            iso = lambda t: datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")   # noqa: E731
            (home / "runtime/usage.json").write_text(json.dumps({
                "fetched_at": now, "five_hour": {"utilization": 10, "resets_at": iso(now + 7200)},
                "seven_day": {"utilization": 10, "resets_at": iso(now + 3 * 86400)}}, indent=2) + "\n")
            # A digest slot due at any hour (DIGEST_HOURS=0, in the scratch copy's instance.conf only): its snapshot is the tick's gh calls
            # when NO_BUILD leaves no drive, so the check sees them whatever the time of day.
            iconf = home / "instance/instance.conf"
            if not iconf.is_file():
                iconf = home / "instance.conf"
            with open(iconf, "a") as f:
                f.write('\nDIGEST_HOURS="0"   # bin/instance-new --check: a digest due at any hour\n')
            for s in SHIMS:
                (shims / s).write_text(f'#!/usr/bin/env bash\n{{ printf %s {s}; for a; do printf " %q" "$a"; done; echo; }} >> {_q(calls)}\nexit 1\n')
                (shims / s).chmod(0o755)
            drop = {"GUILDERY_HOME", "GUILDERY_INSTANCE_CONF", "INKLYNE_DIR", "INKLYNE_REPO", "MODULES_OFF"}
            tenv = {**{k: v for k, v in self._env.items() if k not in drop}, "PATH": f"{shims}:{self._env.get('PATH', '')}",
                    "SECRETS_FILE": f"{tmp}/no-secrets.env", "CLAUDE_CREDENTIALS": f"{tmp}/no-credentials.json",
                    "DISCORD_BOT_ENV": f"{tmp}/no-discord.env"}
            # The tick, then what it left running (observe in the background, a session's runner and its followup tick): every such
            # process names a path under tmp.
            deadline = self._clock() + limit
            a = self._run([str(home / "bin/tick")], env=tenv, timeout=limit)
            if a.code == 0:
                lines.append("tick: ok")
            else:
                lines += [f"tick: exit {a.code}{f' (timeout {limit}s)' if a.code == 124 else ''}", *indent(a.text)]
                failed.append("tick")
            while self._run(["pgrep", "-f", "--", f"{tmp}/"]).code == 0:
                if self._clock() >= deadline:
                    lines.append(f"tick: still running after {limit}s, stopped")
                    self._run(["pkill", "-f", "--", f"{tmp}/"])
                    failed.append("tick-left")
                    break
                self._sleep(1)
            try:
                lines += indent((home / "runtime/logs/tick.log").read_text(errors="replace"), 30)
            except OSError:
                pass
            made = [l for l in calls.read_text(errors="replace").splitlines()]
            lines.append(f"calls: {len(made)}")
            lines += indent("\n".join(l[:300] for l in made))
            hits = [l for l in made if "inklyne" in l.lower()]
            lines.append(f"calls naming inklyne: {len(hits)}")
            if hits:
                lines += indent("\n".join(l[:300] for l in hits))
                failed.append("inklyne")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        if failed:
            lines.append(f"check: failed ({' '.join(failed)})")
            return Result(1, out="\n".join(lines) + "\n")
        lines.append("check: ok")
        return Result(out="\n".join(lines) + "\n")


def _q(p: Path) -> str:
    import shlex
    return shlex.quote(str(p))
