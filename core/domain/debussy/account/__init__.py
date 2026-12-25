"""account: the Account brick, the Claude Code account Debussy's sessions run under (one per machine: the one `claude` is logged in
to). Claude Code keeps the account, and this brick asks it (`claude auth status|login|logout`); Debussy keeps no token, only the
quota's history and the account the instance expects (with the one last seen), in its tables (ADR 0020). It stands above Session,
which it reads. Nothing else may be imported from outside the
brick (the CLI, the gateway, `debussy.build`):

    from debussy.account import Accounts, wire
    accounts = wire(ledger, settings, sessions)     # `Debussy.account`, wired by `debussy.build`
    accounts.show()                         # Account: logged in or not, how, who, on which plan; the login under way; the expected one
    accounts.expect("…", caller)            # the account the instance expects ("" none): a warning when Claude Code is logged in to another
    accounts.login(caller)                  # Login: the address where the person signs in; Claude Code then waits for the code
    accounts.code("…", caller)              # the code that page gave: the account, logged in
    accounts.connect("notion", caller)      # Login: the address where a remote MCP server of `mcp.toml` is signed in;
                                            # `accounts.code(url, caller, mcp="notion")` ends it with the redirect URL the page led to
    accounts.logout(caller)                 # refused while a session runs
    accounts.quota(harness="")             # Quota (harness: the main one's by default): the newest reading of the quota, a run's or the probe's, and whether it is fresh
    accounts.probe(force=False, harness="")  # a stale quota read again by the probe (a tiny run of Claude Code), at most every 30 min
    accounts.set_pace("target", "five_hour", caller)   # the pace asked of the quota (burn|target, on five_hour|seven_day): Quota.pacing
    accounts.history("7d")                  # QuotaHistory: the quota over the period (24h, 7d, 30d), a series per window
    accounts.sample()                       # the engine's pass: who is logged in, when due; the newest reading kept, one per 5 min, 31 days

    accounts.providers()                    # [AccountProvider]: the harnesses with an account, whether the instance added each (card 463), what Claude Code last said of its own
    accounts.add("vibe", caller)             # the Director adds a provider; `remove` logs it out (refused while a session of it runs) and forgets it

    SCHEMA_V1 … SCHEMA_V7    its tables, entries of the one ledger's migrations (`debussy.schema`)

Behind it: model.py (the account, a login, the expected account, the quota, when to probe it, its history's buckets; pure), claude.py (Claude Code's `auth`
commands and the probe, the processes), quota.py (the readings: the runs', kept by Session, and the probe's, in
the ledger; and those kept), store.py (its tables), service.py (`Accounts`). The quota is never read with a token: Claude
Code reports it in the stream of every run (ADR 0020).

DEBUSSY_CLAUDE   the `claude` executable, the one the sessions run (default: claude)
DEBUSSY_CLAUDE_DIR   the instance's Claude Code folder, whose login this brick shows and changes (`Settings.claude_dir`)

`provider.py`: the port, one adapter per harness that has an account (`claude.py`, `vibe.py`), each saying what its account is (`About`);
the service asks that, never a harness's name, and the first provider `wire` gives is the instance's main account (the one expected, whose
quota is read). A verb that names no harness is the main one's.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from debussy.account.claude import Claude, ClaudeAccount
from debussy.account.model import (
    Account,
    AccountCheck,
    AccountProvider,
    Closed,
    Expected,
    KeyAccount,
    Login,
    Pacing,
    Quota,
    QuotaHistory,
    QuotaSampled,
)
from debussy.account.provider import Meter, Provider
from debussy.account.quota import Quotas
from debussy.account.service import Accounts
from debussy.account.store import SCHEMA_V1, SCHEMA_V2, SCHEMA_V3, SCHEMA_V4, SCHEMA_V5, SCHEMA_V6, SCHEMA_V7
from debussy.account.vibe import API, Vibe
from debussy.kernel.clock import now
from debussy.kernel.settings import Settings
from debussy.kernel.sqlite import Ledger
from debussy.session import McpServer, Sessions


def wire(
    ledger: Ledger,
    settings: Settings,
    sessions: Sessions,
    *,
    clock: Callable[[], str] = now,
    server: Callable[[str], McpServer | None] = lambda name: None,
    env_local: Path | None = None,
) -> Accounts:
    """The account of the `claude` the environment names, the one the sessions run; `sessions` says whether one runs (no logout then)
    and what their runs saw of the quota; the probe keeps its reading, and the pass the quota's history, in the ledger; the probe runs
    in the runtime's `probe/` folder. `server`: the remote server `mcp.toml` defines under a name, whose login `connect` makes (Agent's); the values
    of its headers' variables are read in `env_local` (default: the instance's `.env.local`)."""
    claude = ClaudeAccount(
        Claude(settings.env.get("DEBUSSY_CLAUDE", "claude"), config_dir=settings.claude_dir, login_dir=settings.runtime / "mcp-login"),
        settings.runtime,
    )
    home = settings.env.get("HOME")
    vibe = Vibe(
        settings.env.get("DEBUSSY_VIBE", "vibe"),
        settings.vibe_dir,
        api=settings.env.get("DEBUSSY_MISTRAL_API", API),
        home=Path(home) if home else None,
        env={k: v for k in ("MISTRAL_API_KEY",) if (v := settings.env.get(k))},
    )
    providers: list[Provider] = [claude, vibe]  # the first is the main account: the one expected, whose quota is read
    # a quota for each provider that is a `Meter`; what the runs saw of it is Claude's alone
    quotas = {
        p.about.harness: Quotas(
            p, p.about.harness, ledger, clock=clock, runs=(lambda: sessions.rate_limits()) if p.about == claude.about else lambda: None
        )
        for p in providers
        if isinstance(p, Meter)
    }
    if env_local is None and settings.instance is not None:
        env_local = settings.instance.folder / ".env.local"
    return Accounts(ledger, providers, sessions, quotas, clock=clock, server=server, env_local=env_local)


__all__ = [
    "SCHEMA_V1",
    "SCHEMA_V2",
    "SCHEMA_V3",
    "SCHEMA_V4",
    "SCHEMA_V5",
    "SCHEMA_V6",
    "SCHEMA_V7",
    "Account",
    "AccountCheck",
    "AccountProvider",
    "Accounts",
    "Closed",
    "Expected",
    "KeyAccount",
    "Login",
    "Pacing",
    "Quota",
    "QuotaHistory",
    "QuotaSampled",
    "wire",
]
