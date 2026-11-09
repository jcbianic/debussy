"""account: the Claude Code account Debussy's sessions run under (one per machine: the one `claude` is logged in to). Not a brick: Debussy
keeps nothing of it, no table, no token; Claude Code keeps it, and this module asks Claude Code (`claude auth status|login|logout`).
Nothing else may be imported from outside the module (the CLI, the gateway, `debussy.build`):

    from debussy.account import Accounts, wire
    accounts = wire(settings, sessions)     # `Debussy.account`, wired by `debussy.build`
    accounts.show()                         # Account: logged in or not, how, who, on which plan; and the login under way
    accounts.login("claudeai", caller)      # Login: the address where the person signs in; Claude Code then waits for the code
    accounts.code("…", caller)              # the code that page gave: the account, logged in
    accounts.logout(caller)                 # refused while a session runs
    accounts.quota()                        # Quota: the newest reading of the quota, a run's or the probe's, and whether it is fresh
    accounts.probe(force=False)             # a stale quota read again by the probe (a tiny run of Claude Code), at most every 30 min

Behind it: model.py (the account, a login, the quota and when to probe it; pure), claude.py (Claude Code's `auth` commands and the
probe, the processes), quota.py (the readings: the runs', kept by Session, and the probe's, in `<runtime>/quota.json`), service.py
(`Accounts`). The quota is never read with a token: Claude Code reports it in the stream of every run (ADR 0019).

DEBUSSY_CLAUDE   the `claude` executable, the one the sessions run (default: claude)"""

from __future__ import annotations

from collections.abc import Callable

from debussy.account.claude import Claude
from debussy.account.model import Account, Login, Method, Quota, QuotaWindow, Reading
from debussy.account.quota import Quotas
from debussy.account.service import Accounts
from debussy.kernel.clock import now
from debussy.kernel.settings import Settings
from debussy.session import Sessions


def wire(settings: Settings, sessions: Sessions, *, clock: Callable[[], str] = now) -> Accounts:
    """The account of the `claude` the environment names, the one the sessions run; `sessions` says whether one runs (no logout then)
    and what their runs saw of the quota; the probe keeps its reading in the instance's state."""
    claude = Claude(settings.env.get("DEBUSSY_CLAUDE", "claude"))
    return Accounts(claude, sessions, Quotas(claude, sessions, settings.runtime, clock=clock), clock=clock)


__all__ = ["Account", "Accounts", "Login", "Method", "Quota", "QuotaWindow", "Reading", "wire"]
