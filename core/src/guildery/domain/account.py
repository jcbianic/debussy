"""account: the Claude Code account this machine runs under, as `claude auth status --json` reports it.

Pure: it reads the answer of the CLI it is given. Only `loggedIn`, `subscriptionType`, `orgName` and `email` are kept: the organisation id, the
config directory and the method never go further. An email is one of the things a shared page must not show: `masked` writes it `j***@gmail.com`
(the first letter and the domain), the organisation's name too (Claude Code often names it « <email>'s Organization »).
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, replace
from typing import Optional

EMAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
UNAVAILABLE = "claude auth status --json indisponible"
UNREADABLE = "claude auth status --json : sortie illisible"


@dataclass(frozen=True)
class Account:
    """`known` False: the CLI did not answer (`reason` says so, never what it printed). Otherwise `logged_in` and, when it is, the rest."""
    known: bool
    logged_in: bool = False
    email: Optional[str] = None
    organization: Optional[str] = None
    subscription: Optional[str] = None
    reason: Optional[str] = None


def mask_email(s: str) -> str:
    """j***@gmail.com: the first letter and the domain; nothing else. Every email of the text."""
    return EMAIL.sub(lambda m: f"{m[0][0]}***@{m[0].partition('@')[2]}", s)


def masked(a: Account) -> Account:
    return replace(a, email=mask_email(a.email) if a.email else None, organization=mask_email(a.organization) if a.organization else None)


def parse_status(code: int, out: str) -> Account:
    """The account from what `claude auth status --json` printed (`out`) and its exit `code` (127: not found, 124: too slow).
    A JSON object with `loggedIn` is an answer whatever the code (logged out, the CLI exits 1); otherwise the account is unknown."""
    try:
        d = json.loads(out) if out.strip() else None
    except ValueError:
        d = None
    if not isinstance(d, dict) or "loggedIn" not in d:
        return Account(known=False, reason=UNAVAILABLE if code else UNREADABLE)
    one = lambda v, n: (str(v).strip()[:n] or None) if isinstance(v, str) else None   # noqa: E731
    return Account(known=True, logged_in=d.get("loggedIn") is True, email=one(d.get("email"), 200), organization=one(d.get("orgName"), 200),
                   subscription=one(d.get("subscriptionType"), 40))
