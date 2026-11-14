"""claude: Claude Code's own `auth` commands, run on this machine. The only file of the module that starts a process.

    claude = Claude("claude", config_dir=folder)   every command below runs with CLAUDE_CONFIG_DIR=folder, the instance's (made if missing)
    claude.status()                  Answer(code, out, err) of `claude auth status --json`
    claude.logout()                  Answer of `claude auth logout`
    prompt = claude.login()          `claude auth login` started, its sign-in address read (`prompt.url`), waiting for the code
    prompt.answer(code)              the code written on its input, which is then closed: Answer once it has ended
    prompt.ended()                   whether it has ended on its own (the browser on this machine finished the sign-in), and how
    prompt.cancel()                  it is stopped
    claude.probe(folder)             Answer of the smallest `claude -p` that makes Claude Code report the quota (its stream-json), run
                                     in `folder`, empty: haiku, no tool, no setting, no MCP server, nothing kept

A command that cannot start or does not end in time is NOT_FOUND (`CLAUDE`): Claude Code is not there to answer."""

from __future__ import annotations

import os
import re
import subprocess
import threading
from dataclasses import dataclass
from pathlib import Path

from debussy.kernel.errors import not_found

TIMEOUT = 30.0
URL = re.compile(r"https://\S+")
PROBE = (
    "-p", "ok", "--model", "haiku", "--output-format", "stream-json", "--verbose", "--tools", "", "--no-session-persistence",
    "--strict-mcp-config", "--setting-sources", "", "--system-prompt", "Réponds ok.",
)  # fmt: skip


@dataclass(frozen=True)
class Answer:
    code: int
    out: str
    err: str = ""

    @property
    def last(self) -> str:
        """The last line it printed, for a person: why it failed."""
        lines = (self.err.strip() or self.out.strip()).splitlines()
        return lines[-1].strip() if lines else f"code {self.code}"


class Claude:
    def __init__(self, claude: str, *, timeout: float = TIMEOUT, config_dir: Path | None = None):
        self._claude, self._timeout, self._config_dir = claude, timeout, config_dir

    def _env(self) -> dict[str, str] | None:
        """The environment of every command: the instance's folder as CLAUDE_CONFIG_DIR, made if missing (None: Claude Code's own)."""
        if self._config_dir is None:
            return None
        self._config_dir.mkdir(parents=True, exist_ok=True)
        return {**os.environ, "CLAUDE_CONFIG_DIR": str(self._config_dir)}

    def status(self) -> Answer:
        return self._run("auth", "status", "--json")

    def logout(self) -> Answer:
        return self._run("auth", "logout")

    def login(self) -> Prompt:
        argv = [self._claude, "auth", "login"]
        try:
            proc = subprocess.Popen(
                argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=self._env()
            )
        except OSError as e:
            raise not_found("CLAUDE", f"{self._claude} auth login : {e}") from None
        return Prompt(proc, self._timeout)

    def probe(self, folder: Path) -> Answer:
        return self._run(*PROBE, cwd=folder)

    def _run(self, *args: str, cwd: Path | None = None) -> Answer:
        try:
            r = subprocess.run(
                [self._claude, *args],
                capture_output=True,
                text=True,
                timeout=self._timeout,
                stdin=subprocess.DEVNULL,
                cwd=cwd,
                env=self._env(),
            )
        except (OSError, subprocess.TimeoutExpired) as e:
            raise not_found("CLAUDE", f"{self._claude} {' '.join(args)} : {e}") from None
        return Answer(r.returncode, r.stdout, r.stderr)


class Prompt:
    """`claude auth login`, started: what it prints is read by a thread of its own, so that it never blocks on its output."""

    def __init__(self, proc: subprocess.Popen[str], timeout: float):
        self._proc, self._timeout = proc, timeout
        self._printed: list[str] = []
        self._ready = threading.Event()  # its address is read, or it has ended without one
        self.url = ""
        self._reader = threading.Thread(target=self._read, daemon=True, name="claude-auth-login")
        self._reader.start()
        if not self._ready.wait(timeout) or not self.url:
            self.cancel()
            raise not_found("CLAUDE", f"claude auth login n'a pas donné d'adresse où se connecter : {self._said().last}")

    def answer(self, code: str) -> Answer:
        try:
            assert self._proc.stdin is not None
            self._proc.stdin.write(code + "\n")
            self._proc.stdin.close()  # asked again, it reads nothing more and ends
            rc = self._proc.wait(self._timeout)
        except OSError, ValueError, subprocess.TimeoutExpired:
            self.cancel()
            rc = self._proc.wait()
        self._reader.join(self._timeout)
        return self._said(rc)

    def ended(self) -> Answer | None:
        rc = self._proc.poll()
        return None if rc is None else self._said(rc)

    def cancel(self) -> None:
        if self._proc.poll() is None:
            self._proc.kill()
            self._proc.wait()

    def _read(self) -> None:
        out = self._proc.stdout
        assert out is not None
        line: list[str] = []
        for ch in iter(lambda: out.read(1), ""):
            self._printed.append(ch)
            line.append(ch)
            if ch == "\n":
                if not self.url and (m := URL.search("".join(line))):
                    self.url = m.group(0)
                    self._ready.set()
                line = []
        self._ready.set()

    def _said(self, rc: int | None = None) -> Answer:
        """What it printed after its address (its prompt and what followed), as an answer."""
        printed = "".join(self._printed)
        after = printed.split(self.url, 1)[-1] if self.url else printed
        return Answer(-1 if rc is None else rc, after.replace("Paste code here if prompted >", ""))
