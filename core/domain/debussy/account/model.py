"""model: the account, as `claude auth status --json` reports it, a login under way, and its quota as Debussy last read it (pure).

Only what a person needs is kept: whether Claude Code is logged in, how (its method and provider), who (email, organization) and on
which plan (its subscription). The organization's id, Claude Code's folders and its tokens never cross: nothing here reads them."""

from __future__ import annotations

import json
from datetime import UTC, datetime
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


# ------------------------------------------------------------------------------------------------------------------------- quota

STALE_S = 30 * 60  # a reading older than this is stale: a person looking at it may have the probe read it again, once per STALE_S


class QuotaWindow(View):
    """A window of the account's rate limit: its kind (five_hour, seven_day…), the share used (0 to 1), when it starts again, Claude
    Code's word on it (allowed, allowed_warning, rejected). `reset`: it started again since it was read, so what it holds now is not
    known."""

    kind: str
    used: float
    resets_at: str
    status: str
    reset: bool = False


class Reading(View):
    """One reading of the quota: when, its windows, and who read it: a run of a session (`run`, its name), or the probe (`probe`)."""

    seen_at: str
    windows: list[QuotaWindow]
    source: Literal["run", "probe"]
    session_name: str = ""


class Quota(View):
    """The account's quota as Debussy last read it: the newest reading of a run or of the probe (none: never read), whether it is
    fresh (read less than STALE_S ago), and how the probe last went."""

    reading: Reading | None = None
    fresh: bool = False
    probed_at: str | None = None  # when the probe last tried
    problem: str = ""  # why it failed then; "" it read the quota


def quota_of(readings: list[Reading | None], probed_at: str | None, problem: str, now: str) -> Quota:
    """The newest of the readings, each window marked `reset` when its reset has passed since."""
    newest = max((r for r in readings if r is not None), key=lambda r: r.seen_at, default=None)
    if newest is not None:
        windows = [w.model_copy(update={"reset": bool(w.resets_at) and w.resets_at <= now}) for w in newest.windows]
        newest = newest.model_copy(update={"windows": windows})
    fresh = newest is not None and seconds(newest.seen_at, now) < STALE_S
    return Quota(reading=newest, fresh=fresh, probed_at=probed_at, problem=problem)


def probe_due(q: Quota, now: str) -> bool:
    """A person looks at a stale quota and the probe has not tried for STALE_S: it reads it again (it spends a little of the quota)."""
    return not q.fresh and (q.probed_at is None or seconds(q.probed_at, now) >= STALE_S)


def seconds(since: str, now: str) -> float:
    """The seconds between two of the ledger's time stamps (UTC, to the second)."""
    return (_at(now) - _at(since)).total_seconds()


def _at(stamp: str) -> datetime:
    return datetime.strptime(stamp, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=UTC)
