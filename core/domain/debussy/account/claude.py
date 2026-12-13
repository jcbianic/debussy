"""claude: Claude Code's own `auth` commands, run on this machine, and `ClaudeAccount`, which gives them to the port (provider.py). With
`vibe.py`, the only files of the module that start a process.

    claude = Claude("claude", config_dir=folder)   every command below runs with CLAUDE_CONFIG_DIR=folder, the instance's (made if missing)
    claude.status()                  Answer(code, out, err) of `claude auth status --json`
    claude.status(here=True)         the same, in Claude Code's own folder (no CLAUDE_CONFIG_DIR): what this machine is logged in to
    claude.logout()                  Answer of `claude auth logout`
    prompt = claude.login()          `claude auth login` started, its sign-in address read (`prompt.url`), waiting for the code
    prompt.answer(code)              the code written on its input, which is then closed: Answer once it has ended
    prompt.ended()                   whether it has ended on its own (the browser on this machine finished the sign-in), and how
    prompt.cancel()                  it is stopped
    claude.probe(folder)             Answer of the smallest `claude -p` that makes Claude Code report the quota (its stream-json), run
                                     in `folder`, empty: haiku, no tool, no setting, no MCP server, nothing kept

A command that cannot start or does not end in time is NOT_FOUND (`CLAUDE`): Claude Code is not there to answer."""

from __future__ import annotations

import json
import os
import re
import subprocess
import threading
from collections.abc import Mapping
from pathlib import Path
from typing import Any, Literal

from debussy.account.model import Account, QuotaWindow
from debussy.account.provider import About, Measure, Probe, Status
from debussy.account.provider import Answer as Answer  # re-exported: the Claude adapter's own words
from debussy.kernel.errors import not_found
from debussy.session import McpServer, rate_windows_of

TIMEOUT = 30.0
URL = re.compile(r"https://\S+")
PROBE = (
    "-p", "ok", "--model", "haiku", "--output-format", "stream-json", "--verbose", "--tools", "", "--no-session-persistence",
    "--strict-mcp-config", "--setting-sources", "", "--system-prompt", "Réponds ok.",
)  # fmt: skip


class Claude:
    def __init__(self, claude: str, *, timeout: float = TIMEOUT, config_dir: Path | None = None, login_dir: Path | None = None):
        self._claude, self._timeout, self._config_dir, self._login_dir = claude, timeout, config_dir, login_dir

    def _env(self, here: bool = False) -> dict[str, str] | None:
        """The environment of every command: the instance's folder as CLAUDE_CONFIG_DIR, made if missing (None: Claude Code's own).
        `here`: this machine's, without the instance's folder (and without the one the shell may name)."""
        if here:
            return {k: v for k, v in os.environ.items() if k != "CLAUDE_CONFIG_DIR"}
        if self._config_dir is None:
            return None
        self._config_dir.mkdir(parents=True, exist_ok=True)
        return {**os.environ, "CLAUDE_CONFIG_DIR": str(self._config_dir)}

    def status(self, here: bool = False) -> Answer:
        return self._run("auth", "status", "--json", here=here)

    def logout(self) -> Answer:
        return self._run("auth", "logout")

    def login(self) -> Prompt:
        return self._start(("auth", "login"), None, "code")

    def declare(self, name: str, server: McpServer, values: Mapping[str, str]) -> None:
        """The remote server written to Claude Code's local scope of the login folder, as the launch would give it (same name, url and
        headers: the token is keyed by them, M2b), a former one of that name removed first. Never the user's scope, never an agent's folder.
        A header's value is on the command line of `mcp add` for its duration and in Claude Code's own config: declared, not proved (ADR 0018),
        the same value the launch's 0600 file holds."""
        entry = server.config(values)
        folder = self._login_folder()
        self._run("mcp", "remove", name, "--scope", "local", cwd=folder)  # absent is fine
        headers = [x for k, v in entry.get("headers", {}).items() for x in ("--header", f"{k}: {v}")]
        said = self._run("mcp", "add", "--scope", "local", "--transport", server.transport, name, server.url, *headers, cwd=folder)
        if said.code != 0:  # what Claude Code said may repeat a value, reformatted: only the verb and the code are told
            raise not_found("CLAUDE", f"claude mcp add {name} a refusé la déclaration (code {said.code})")

    def connect(self, name: str) -> Prompt:
        return self._start(("mcp", "login", name, "--no-browser"), self._login_folder(), "redirect")

    def _login_folder(self) -> Path:
        """The folder `mcp` commands run in: Claude Code keeps a local server by folder, so one declared here is seen by no agent."""
        assert self._login_dir is not None, "a Claude that logs in to servers is given a folder"
        self._login_dir.mkdir(parents=True, exist_ok=True)
        return self._login_dir

    def _start(self, args: tuple[str, ...], cwd: Path | None, wants: Literal["code", "redirect"]) -> Prompt:
        try:
            proc = subprocess.Popen(
                [self._claude, *args],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                cwd=cwd,
                env=self._env(),
            )
        except OSError as e:
            raise not_found("CLAUDE", f"{self._claude} {' '.join(args[:2])} : {e}") from None
        return Prompt(proc, self._timeout, wants)

    def probe(self, folder: Path) -> Answer:
        return self._run(*PROBE, cwd=folder)

    def _run(self, *args: str, cwd: Path | None = None, here: bool = False) -> Answer:
        try:
            r = subprocess.run(
                [self._claude, *args],
                capture_output=True,
                text=True,
                timeout=self._timeout,
                stdin=subprocess.DEVNULL,
                cwd=cwd,
                env=self._env(here),
            )
        except (OSError, subprocess.TimeoutExpired) as e:
            # the verb alone: `mcp add` carries a header's value, which `TimeoutExpired` repeats in its text
            raise not_found("CLAUDE", f"{self._claude} {' '.join(args[:2])} : {type(e).__name__}") from None
        return Answer(r.returncode, r.stdout, r.stderr)


class ClaudeAccount:
    """Claude Code as a `Provider` (provider.py): `Claude`'s commands, read as the port says them. Its `quota` reads the probe's lines."""

    about = About("claude", "CLAUDE", "Claude Code n'est pas connecté")

    def __init__(self, claude: Claude, runtime: Path | None = None):
        self.claude = claude
        self._runtime = runtime

    def status(self) -> Status:
        said = self.claude.status()
        a = parse(said.code, said.out)
        return Status(a.logged_in, a.method, a.provider, a.email, a.organization, a.plan, a.expires_at)

    def login(self) -> Prompt:
        return self.claude.login()

    def machine(self) -> Status:
        a = parse(*(lambda said: (said.code, said.out))(self.claude.status(here=True)))
        return Status(a.logged_in, a.method, a.provider, a.email, a.organization, a.plan, a.expires_at)

    def adopt(self) -> Prompt:
        """`auth login`, and nothing else: the browser, if it is signed in to claude.ai, concludes it. No credential of the machine is read
        or copied (card 463, ADR 0020 D11)."""
        return self.claude.login()

    def logout(self) -> Answer:
        return self.claude.logout()

    def declare(self, name: str, server: McpServer, values: Mapping[str, str]) -> None:
        self.claude.declare(name, server, values)

    def connect(self, name: str) -> Prompt:
        return self.claude.connect(name)

    def probe(self, folder: Path) -> Probe:
        said = self.claude.probe(folder)
        return Probe(said.code == 0, said.last, tuple(said.out.splitlines()))

    def measure(self) -> Measure:
        """The quota, as Claude Code says it in the smallest run (the probe), made in an empty folder of the runtime: the probe reads no
        project's settings or memory. No window said is a DomainError."""
        assert self._runtime is not None, "a ClaudeAccount that measures is given a runtime"
        folder = self._runtime / "probe"
        folder.mkdir(parents=True, exist_ok=True)
        said = self.probe(folder)
        windows = tuple(QuotaWindow(**w.model_dump()) for w in rate_windows_of(list(said.lines)))
        if not windows:
            raise not_found("CLAUDE", f"Claude Code n'a pas dit le quota ({said.why})")
        return Measure(windows)


class Prompt:
    """`claude auth login`, started: what it prints is read by a thread of its own, so that it never blocks on its output."""

    def __init__(self, proc: subprocess.Popen[str], timeout: float, wants: Literal["code", "key", "redirect"] = "code"):
        self._proc, self._timeout, self.wants = proc, timeout, wants
        self._printed: list[str] = []
        self._ready = threading.Event()  # its address is read, or it has ended without one
        self.url = ""
        self._reader = threading.Thread(target=self._read, daemon=True, name="claude-auth-login")
        self._reader.start()
        if not self._ready.wait(timeout) or not self.url:
            self.cancel()
            raise not_found("CLAUDE", f"claude n'a pas donné d'adresse où se connecter : {self._said().last}")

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


def parse(code: int, out: str) -> Account:
    """The account from what `claude auth status --json` printed and its exit code. A JSON object with `loggedIn` is an answer, whatever
    the code (logged out, Claude Code exits 1); anything else is NOT_FOUND, without what it printed."""
    try:
        d: Any = json.loads(out)
    except ValueError:
        d = None
    if not isinstance(d, dict) or "loggedIn" not in d:
        raise not_found("CLAUDE", f"claude auth status ne dit pas qui est connecté (code {code}) : Claude Code est-il installé ?")
    return Account(
        logged_in=d["loggedIn"] is True,
        method=text(d.get("authMethod"), 40),
        provider=text(d.get("apiProvider"), 40),
        email=text(d.get("email"), 200),
        organization=text(d.get("orgName"), 200),
        plan=text(d.get("subscriptionType"), 40),
        expires_at=text(d.get("loginExpiresAt"), 40),
    )


def text(v: object, most: int) -> str:
    return v.strip()[:most] if isinstance(v, str) else ""
