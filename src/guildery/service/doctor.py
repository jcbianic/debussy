"""doctor: what the engine needs on this machine, checked; nothing is changed (but the quota cache bin/usage check may refresh).

  check()   one Finding per need, in the order bin/doctor prints them: ok, or missing with the command that brings it
            (brew on macOS: GNU date, stat, find and sed, nproc, flock, bash 5 come from Homebrew there, ahead of the system's
            in PATH; lsof reads the Usine's omp sessions where there is no /proc). The tools are the ones found in PATH, as
            the scripts (#!/usr/bin/env bash) find them. Last, the quota: bin/usage check reads it (exit 0 to 3, not 4
            « unknown »), with its token from Claude Code's credentials file or, none (macOS), the Keychain.

`run(argv) -> (exit code, stdout)` and `which(name) -> path | None` are the machine; a test gives its own.
"""
from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Mapping, Optional

Run = Callable[[list], "tuple[int, str]"]

GNUBIN = 'brew install coreutils, then put "$(brew --prefix)/opt/coreutils/libexec/gnubin" first in PATH'


@dataclass(frozen=True)
class Finding:
    name: str
    hint: str
    ok: bool

    @property
    def line(self) -> str:
        return f"ok       {self.name}" if self.ok else f"missing  {self.name}: {self.hint}"


def run_command(argv: list) -> "tuple[int, str]":
    """The machine's `run`: the exit code and stdout of a command, (127, "") when it cannot start or takes over a minute."""
    try:
        r = subprocess.run(argv, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=60)
        return r.returncode, r.stdout
    except (OSError, subprocess.SubprocessError):
        return 127, ""


class Doctor:
    def __init__(self, home: Path | str, environ: Mapping[str, str], *, run: Run = run_command,
                 which: Callable[[str], Optional[str]] = shutil.which, has_proc: Optional[bool] = None):
        self._home, self._env, self._run, self._which = Path(home), environ, run, which
        self._proc = Path("/proc").is_dir() if has_proc is None else has_proc

    def check(self) -> "list[Finding]":
        out: "list[Finding]" = []

        def add(name: str, hint: str, ok: bool) -> None:
            out.append(Finding(name, hint, bool(ok)))

        def gnu(*argv: str) -> bool:
            return "GNU" in self._run(list(argv))[1]

        code, ver = self._run(["bash", "-c", 'echo "${BASH_VERSINFO[0]}"'])
        add("bash >= 5", 'brew install bash, then put "$(brew --prefix)/bin" first in PATH', code == 0 and ver.strip().isdigit() and int(ver) >= 5)
        add("GNU date (date -d)", GNUBIN, self._run(["date", "-d", "@0", "+%s"]) == (0, "0\n"))
        add("GNU stat (stat -c)", GNUBIN, self._run(["stat", "-c", "%Y", "."])[1].strip().isdigit())
        add("GNU find (find -printf)", 'brew install findutils, then put "$(brew --prefix)/opt/findutils/libexec/gnubin" first in PATH', gnu("find", "--version"))
        add("GNU sed (sed -i)", 'brew install gnu-sed, then put "$(brew --prefix)/opt/gnu-sed/libexec/gnubin" first in PATH', gnu("sed", "--version"))
        add("nproc", GNUBIN, self._which("nproc"))
        add("flock", "brew install flock", self._which("flock"))
        add("jq", "brew install jq", self._which("jq"))
        add("git", "brew install git", self._which("git"))
        if self._which("gh"):
            add("gh (logged in)", "gh auth login", self._run(["gh", "auth", "status"])[0] == 0)
        else:
            add("gh", "brew install gh, then gh auth login", False)
        add("python3 >= 3.12", "brew install python@3.12", self._run(["python3", "-c", "import sys; sys.exit(sys.version_info < (3, 12))"])[0] == 0)
        add("node", "brew install node", self._which("node"))
        add("omp", "curl -fsSL https://raw.githubusercontent.com/can1357/oh-my-pi/main/scripts/install.sh | sh", self._which("omp"))
        add("setsid or perl", "brew install perl", self._which("setsid") or self._which("perl"))
        if not self._proc:
            add("lsof (no /proc)", "lsof ships with macOS in /usr/sbin: put it in PATH", self._which("lsof"))
        creds = self._env.get("CLAUDE_CREDENTIALS") or str(Path(self._env.get("HOME", "")) / ".claude/.credentials.json")
        if Path(creds).exists():
            src = f"credentials file {creds}"
        elif self._which("security"):
            src = "Keychain, Claude Code-credentials"
        else:
            src = f"neither {creds} nor a Keychain"
        add(f"quota readable ({src})", "bin/usage check says unknown: log Claude Code in (claude, then /login), then bin/usage refresh",
            self._run([str(self._home / "bin/usage"), "check"])[0] in (0, 1, 2, 3))
        return out
