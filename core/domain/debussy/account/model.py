"""model: the account, as `claude auth status --json` reports it, and a login under way (pure).

Only what a person needs is kept: whether Claude Code is logged in, how (its method and provider), who (email, organization) and on
which plan (its subscription). The organization's id, Claude Code's folders and its tokens never cross: nothing here reads them."""

from __future__ import annotations

import json
from typing import Any, Literal

from debussy.kernel.errors import not_found
from debussy.kernel.views import View

type Method = Literal["claudeai", "console"]  # a Claude subscription (the default), or the Anthropic Console (billed by API usage)


class Login(View):
    """A login under way: `claude auth login` waits for the code the page at `url` gives once the person has signed in there."""

    url: str
    method: Method
    started_at: str


class Account(View):
    """The Claude Code account Debussy's sessions run under. Each text is "" when Claude Code does not say it."""

    logged_in: bool
    method: str = ""  # how Claude Code is authenticated (`authMethod`: claude.ai, oauth_token, api_key…)
    provider: str = ""  # who serves the model (`apiProvider`: firstParty, bedrock, vertex…)
    email: str = ""
    organization: str = ""
    plan: str = ""  # the subscription (`subscriptionType`: pro, max, team…)
    expires_at: str = ""  # when the login ends (`loginExpiresAt`), when it does
    login: Login | None = None  # a login under way, waiting for its code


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
