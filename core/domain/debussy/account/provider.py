"""provider: the second port of the account brick (ADR 0020 D12): what the account of a harness's CLI is, said once, in no CLI's words.
Claude Code answers it with its `auth` commands (`claude.py`), Mistral Vibe with the key in its folder (`vibe.py`).

    provider.status()        Status: logged in or not, how, who and on which plan when the CLI says it, the key's last characters, when it
                             ends, where it comes from. A text the CLI does not say is "".
    prompt = provider.login()    Prompt: where to sign in (`url`, may be "") and what is awaited (`wants`: a `code`, or a `key`)
    prompt.answer(secret)    what was awaited, given: Answer once the login has ended. The secret goes nowhere else.
    prompt.ended()           Answer if it has ended on its own (the browser on this machine finished), else None
    prompt.cancel()          it is stopped
    provider.machine()       Status of what this machine already has outside the instance (Claude Code's own login, a Mistral key of `~/.vibe`
                             or the environment): read on demand, kept nowhere, the secret never in it (only its last characters)
    provider.adopt()         Prompt: the login of that connection, which may end on its own: Claude Code's `auth login` (the browser, already
                             signed in, concludes it; no credential is copied), Vibe's key copied from the machine and tried, ended already
    provider.logout()        Answer
    provider.probe(folder)   Probe: the smallest run of the CLI, in `folder` (empty), that proves the account works

    meter.measure()          (the protocol `Meter`, apart) Measure: the quota's windows, or DomainError(why) when it could not be read

    setup.setup()            (the protocol `Setup`, apart: only a CLI that has a sign-in screen of its own) the CLI's own sign-in run in
                             the caller's terminal, waited for: Answer (its exit code). The port above does not change.

    provider.about           About: what its account is, which the brick's rules ask instead of its name: the harness whose CLI's account it
                             is, the code of its NOT_FOUND, the line that says nobody is logged in, the key its login is, if it is one

A provider that cannot start its CLI or sees it not end in time raises NOT_FOUND (its code: CLAUDE, VIBE): the CLI is not there. A secret
(a code, a key) is never in what a provider says: not in `Status`, `Answer`, `Probe`, nor in an error."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Protocol, runtime_checkable

from debussy.account.model import QuotaWindow
from debussy.session import McpServer


@dataclass(frozen=True)
class About:
    """What the account of a harness's CLI is, said once by its provider. `harness`: the harness (the key `Sessions.harnesses` gives it);
    `code`: the code of the NOT_FOUND its CLI's absence raises; `logged_out`: the line that says no account is there; `key`: the name of
    the key its login is, kept in the instance's folder and shown by its last characters (`KeyAccount`); "" for an identity its CLI
    keeps."""

    harness: str
    code: str
    logged_out: str
    key: str = ""


@dataclass(frozen=True)
class Answer:
    """What a command of the CLI came to: its exit code and what it printed."""

    code: int
    out: str
    err: str = ""

    @property
    def last(self) -> str:
        """The last line it printed, for a person: why it failed."""
        lines = (self.err.strip() or self.out.strip()).splitlines()
        return lines[-1].strip() if lines else f"code {self.code}"


@dataclass(frozen=True)
class Status:
    logged_in: bool
    method: str = ""  # how the CLI is authenticated (claude.ai, api_key…)
    provider: str = ""  # who serves the model
    email: str = ""
    organization: str = ""
    plan: str = ""
    expires_at: str = ""
    hint: str = ""  # the last characters of the key, when the login is a key
    source: str = ""  # where the login comes from (`.env`…)


@dataclass(frozen=True)
class Probe:
    """The smallest run of the CLI: `ok` when it answered, `why` the last thing it said, `lines` all it printed (stdout, by line)."""

    ok: bool
    why: str = ""
    lines: tuple[str, ...] = ()


@runtime_checkable
class Prompt(Protocol):
    url: str

    @property
    def wants(self) -> Literal["code", "key", "redirect"]: ...  # read-only: an adapter may say fewer (Vibe's is always a key)

    def answer(self, secret: str) -> Answer: ...
    def ended(self) -> Answer | None: ...
    def cancel(self) -> None: ...


@runtime_checkable
class Provider(Protocol):
    about: About

    def status(self) -> Status: ...
    def login(self) -> Prompt: ...
    def machine(self) -> Status: ...
    def adopt(self) -> Prompt: ...
    def logout(self) -> Answer: ...
    def probe(self, folder: Path) -> Probe: ...


@dataclass(frozen=True)
class Measure:
    """What a harness's quota came to when it was measured: its windows; `blank` why there is none (`billed`: no allowance, billed by use;
    `denied`: the reading was refused), "" when it is simply empty; `source`: `probe` for a run of the CLI, `provider` for its service."""

    windows: tuple[QuotaWindow, ...] = ()
    blank: Literal["", "billed", "denied"] = ""
    source: Literal["probe", "provider"] = "probe"


@runtime_checkable
class Meter(Protocol):
    """A harness whose quota can be read, apart from `Provider` as `Setup` is: a harness with no quota has no `measure`. A quota that
    could not be read is a DomainError whose `why` holds no key."""

    def measure(self) -> Measure: ...


@runtime_checkable
class Connect(Protocol):
    """A CLI that logs in to the MCP servers it declares (Claude Code's `mcp login`), apart from `Provider` as `Setup` is: `declare` adds
    the remote server to its own scope (replacing one of that name), `login` starts the login of a server it knows by name, whose
    prompt `wants` the `redirect` URL pasted back."""

    def declare(self, name: str, server: McpServer, values: Mapping[str, str]) -> None: ...
    def connect(self, name: str) -> Prompt: ...


@runtime_checkable
class Setup(Protocol):
    """A CLI that signs in on its own screen, which takes the terminal: Mistral Vibe's `--setup`. Only a CLI-side caller with a terminal
    can use it (the gateway has none), which is why it is no part of `Provider`."""

    def setup(self) -> Answer: ...
