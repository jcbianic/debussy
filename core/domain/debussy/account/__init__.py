"""account: the Claude Code account Debussy's sessions run under (one per machine: the one `claude` is logged in to). Not a brick: Debussy
keeps nothing of it, no table, no token; Claude Code keeps it, and this module asks Claude Code (`claude auth status|login|logout`).
Nothing else may be imported from outside the module (the CLI, the gateway, `debussy.build`):

    from debussy.account import Accounts, wire
    accounts = wire(settings, sessions)     # `Debussy.account`, wired by `debussy.build`
    accounts.show()                         # Account: logged in or not, how, who, on which plan; and the login under way
    accounts.login("claudeai", caller)      # Login: the address where the person signs in; Claude Code then waits for the code
    accounts.code("…", caller)              # the code that page gave: the account, logged in
    accounts.logout(caller)                 # refused while a session runs

Behind it: model.py (the account and a login, read from Claude Code's answer; pure), claude.py (Claude Code's `auth` commands, the
processes), service.py (`Accounts`).

DEBUSSY_CLAUDE   the `claude` executable, the one the sessions run (default: claude)"""

from __future__ import annotations

from collections.abc import Callable

from debussy.account.claude import Claude
from debussy.account.model import Account, Login, Method
from debussy.account.service import Accounts
from debussy.kernel.clock import now
from debussy.kernel.settings import Settings
from debussy.session import Sessions


def wire(settings: Settings, sessions: Sessions, *, clock: Callable[[], str] = now) -> Accounts:
    """The account of the `claude` the environment names, the one the sessions run; `sessions` says whether one runs (no logout then)."""
    return Accounts(Claude(settings.env.get("DEBUSSY_CLAUDE", "claude")), sessions, clock=clock)


__all__ = ["Account", "Accounts", "Login", "Method", "wire"]
