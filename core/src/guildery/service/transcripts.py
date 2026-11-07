"""transcripts: move the Guildery's session transcripts off the system partition, once (proposal 2026-10-03-d31).

  relocate()   copy omp's sessions dir (all of it the Guildery's) and Claude Code's guildery*/<product>* project dirs to
               <cache>/transcripts with rsync -a, check every file arrived identical (checksums), then replace each original with a
               symlink to its copy: the paths bin/guildery, bin/converse and bin/lib/factory.py read do not change. The Director's other
               Claude projects stay where they are. Idempotent: a dir already relocated is skipped, an interrupted run resumes; run it
               again later to move the project dirs of newer worktrees.

It refuses (exit 75), moving nothing, while an omp session or a Guildery Claude Code process (cwd in a guildery/<product> dir) runs: a session writing during a move across partitions would lose the end of its transcript. So it never runs from a
Guildery session: pause the tick, run it from a plain shell. Exit 0 done, 1 error, 75 busy (and 1 too when a path was
left alone for being a symlink to somewhere else).

`run(argv) -> Answer` is rsync and ps; `proc` the folder the processes' cwd is read from (/proc: none on macOS, where a Claude process is
counted busy to be safe).
"""
from __future__ import annotations

import os
import shlex
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Mapping

from guildery.repository import command
from guildery.repository.settings import Settings


@dataclass(frozen=True)
class Result:
    code: int = 0
    out: str = ""
    err: str = ""


class _Stop(Exception):
    def __init__(self, code: int, message: str):
        super().__init__(message)
        self.code = code


def ours(slug: str, product: str = "") -> bool:
    """A Claude project slug of the Guildery's: its path (every `/` and `.` a `-`) holds -guildery or -<product>, the name of the
    product checkout's folder (PRODUCT_DIR) when there is one."""
    return "-guildery" in slug or bool(product and f"-{product}" in slug)


class Transcripts:
    @classmethod
    def open(cls, home: Path | str, environ: "Mapping[str, str] | None" = None) -> "Transcripts":
        """The real thing: omp's dir (PI_CODING_AGENT_DIR, else ~/.omp/agent), Claude Code's (CLAUDE_CONFIG_DIR, else ~/.claude) and the
        cache guildery.conf says (GUILDERY_CACHE)."""
        env = os.environ if environ is None else environ
        user = Path(env.get("HOME") or Path.home())
        return cls(env.get("PI_CODING_AGENT_DIR") or user / ".omp/agent", env.get("CLAUDE_CONFIG_DIR") or user / ".claude",
                   (s := Settings.load(home, environ)).get("GUILDERY_CACHE"), product=Path(s.get("PRODUCT_DIR") or "").name)

    def __init__(self, omp_dir: Path | str, claude_dir: Path | str, cache: Path | str, *, run: Callable = command.run,
                 proc: Path | str = "/proc", pid: int | None = None, which: Callable[[str], "str | None"] = shutil.which, product: str = ""):
        self._omp, self._claude, self._cache = Path(omp_dir), Path(claude_dir), Path(cache)
        self._product = product
        self._run, self._proc, self._pid, self._which = run, Path(proc), os.getpid() if pid is None else pid, which

    def relocate(self) -> Result:
        out: "list[str]" = []
        err: "list[str]" = []
        try:
            return self._relocate(out, err)
        except _Stop as e:
            err.append(str(e) + ("\n" if not str(e).endswith("\n") else ""))
            return Result(e.code, "".join(out), "".join(err))

    def _relocate(self, out: "list[str]", err: "list[str]") -> Result:
        cache, dest = self._cache, self._cache / "transcripts"
        if not (cache.is_dir() and os.access(cache, os.W_OK)):
            raise _Stop(1, f"relocate-transcripts: {cache} missing or not writable (FastData mounted?): nothing moved")
        if not self._which("rsync"):
            raise _Stop(1, "relocate-transcripts: rsync not found: nothing moved")
        self._refuse_if_busy("moved")
        # Source -> copy pairs, and what each pair needs.
        pairs = [(self._omp / "sessions", dest / "omp-sessions")]
        for d in sorted((self._claude / "projects").glob("*/")):
            if d.name and ours(d.name, self._product):
                pairs.append((d, dest / "claude-projects" / d.name))
        todo: "list[tuple[Path, Path]]" = []
        done: "list[tuple[Path, Path]]" = []
        problems = 0
        for s, t in pairs:
            if s.is_symlink():
                if os.path.realpath(s) == os.path.realpath(t):
                    out.append(f"already relocated: {s}\n")
                    done.append((s, t))
                else:
                    err.append(f"skipped: {s} is a symlink to {os.readlink(s)}, not to {t}\n")
                    problems = 1
            elif s.is_dir():
                t.mkdir(parents=True, exist_ok=True)
                self._rsync("-a", f"{s}/", f"{t}/")
                todo.append((s, t))
        # A session may have started during the copy: check again before touching any original. The copies stay; the next run only sends
        # what changed.
        if todo:
            self._refuse_if_busy("replaced")
        for s, t in todo:
            self._rsync("-a", f"{s}/", f"{t}/")
            diff = self._diff(s, t)
            if diff:
                raise _Stop(1, f"relocate-transcripts: copy of {s} differs from it, original kept:\n{diff}")
            old = Path(f"{s}.relocating.{self._pid}")
            os.rename(s, old)
            os.symlink(t, s)
            if os.path.realpath(s) == os.path.realpath(t) and not self._diff(old, s):
                shutil.rmtree(old)
                out.append(f"relocated: {s} -> {t}\n")
                done.append((s, t))
            else:
                s.unlink(missing_ok=True)
                os.rename(old, s)
                raise _Stop(1, f"relocate-transcripts: the symlink {s} does not show the copy, original restored")
        if done:
            out.append("\nRollback (FastData lost, or to undo): for each dir, remove the link and copy the dir back:\n")
            for s, t in done:
                out.append(f"  rm {shlex.quote(str(s))} && rsync -a {shlex.quote(str(t) + '/')} {shlex.quote(str(s) + '/')}\n")
        return Result(problems, "".join(out), "".join(err))

    def _rsync(self, *args: str) -> None:
        a = self._run(["rsync", *args])
        if a.code:
            raise _Stop(1, f"relocate-transcripts: rsync {' '.join(args)} failed ({a.code}): {a.err.strip()}")

    def _diff(self, a: Path, b: Path) -> str:
        """What differs between two folders, by checksum (`rsync -anc --itemize-changes`): "" when they are identical."""
        r = self._run(["rsync", "-anc", "--itemize-changes", f"{a}/", f"{b}/"])
        if r.code:
            raise _Stop(1, f"relocate-transcripts: rsync -anc failed ({r.code}): {r.err.strip()}")
        return r.out.strip("\n")

    def _busy(self) -> "list[str]":
        """The processes that forbid the move, one per line: every omp agent (not its __omp_* helpers, which write no transcript),
        every Claude Code process whose cwd maps to one of our project slugs (unreadable cwd: counted, to be safe)."""
        found = []
        for line in self._run(["ps", "-eo", "pid=,args="]).out.splitlines():
            words = line.split()
            if len(words) < 2:
                continue
            pid, a0, a1, rest = words[0], words[1], (words[2] if len(words) > 2 else ""), words[3:]
            base = lambda w: w.rsplit("/", 1)[-1]   # noqa: E731
            if base(a0) == "omp" or base(a1) == "omp":
                if "__omp_" not in f" {a0} {a1} {' '.join(rest)} ":
                    found.append(f"{pid} omp {a1} {' '.join(rest)[:60]}")
            elif base(a0) == "claude" or base(a1) == "claude":
                try:
                    cwd = os.readlink(self._proc / pid / "cwd")
                except OSError:
                    cwd = ""
                if not cwd or ours(cwd.replace("/", "-").replace(".", "-"), self._product):
                    found.append(f"{pid} claude (cwd {cwd or 'unknown'})")
        return found

    def _refuse_if_busy(self, what: str) -> None:
        if busy := self._busy():
            raise _Stop(75, f"relocate-transcripts: sessions running, nothing {what}:\n" + "\n".join(busy) +
                        "\nPause the tick, wait for the sessions to end, run it again.")
