"""model: the account, as `claude auth status --json` reports it, a login under way, the account the instance expects, its quota as
Debussy last read it, and the quota's history (pure).

Only what a person needs is kept: whether Claude Code is logged in, how (its method and provider), who (email, organization) and on
which plan (its subscription). The organization's id, Claude Code's folders and its tokens never cross: nothing here reads them."""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any, Literal

from debussy.kernel import clock
from debussy.kernel.errors import invalid, not_found
from debussy.kernel.views import View


class Login(View):
    """A login under way: `claude auth login` waits for the code the page at `url` gives once the person has signed in there."""

    url: str
    started_at: str
    wants: str = "code"  # what the person gives it: the `code` the page shows (Claude Code), or a `key` made at `url` (Mistral Vibe)


class Expected(View):
    """The account this instance expects Claude Code to be logged in to, and the one Claude Code was last seen logged in to: they
    differ when it is logged in to another. A warning, never a gate: the sessions still run (ADR 0020, D9)."""

    email: str = ""  # the expected account's email; "" none is expected
    seen: str = ""  # the email Claude Code was last seen logged in to; "" logged out, or never asked
    seen_at: str | None = None  # when Claude Code was last asked
    differs: bool = False  # an account is expected, and Claude Code is logged in to another


def expected_of(email: str, seen: str, seen_at: str | None) -> Expected:
    """The expected account against the one seen; an email is compared without its case."""
    return Expected(email=email, seen=seen, seen_at=seen_at, differs=bool(email and seen) and email.casefold() != seen.casefold())


def email_of(said: str) -> str:
    """The email of an account to expect, trimmed; "" expects none. INVALID when it is not an email."""
    email = said.strip()
    if email and (
        len(email) > 200 or email.count("@") != 1 or any(c.isspace() for c in email) or email.startswith("@") or email.endswith("@")
    ):
        raise invalid("EMAIL", f"« {email[:60]} » n'est pas l'email d'un compte")
    return email


def look_due(e: Expected, now: str) -> bool:
    """An account is expected and Claude Code was not asked who is logged in for STALE_S: ask it again (a process, about a second)."""
    return bool(e.email) and (e.seen_at is None or seconds(e.seen_at, now) >= STALE_S)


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
    expected: Expected = Expected()  # the account the instance expects, against this one


class KeyAccount(Account):
    """The account of a harness whose login is a key (Mistral Vibe's, ADR 0020 D12): what its CLI does not say stays "" (`email`,
    `organization`, `expires_at`; `plan` is the type Vibe cached for the key, `chat`, `api` or "": ADR 0020 D12 amended). Claude Code's account keeps its shape."""

    harness: str = "vibe"
    hint: str = ""  # the last four characters of the key (never more; "" for a key too short to be hinted at)
    source: str = ""  # where the key is read from (`.env`)


class AccountCheck(View):
    """An account and what trying it came to (`Accounts.check`): `ok` when the CLI answered, `why` what it said when not, `at` when.
    Kept nowhere."""

    account: Account | KeyAccount
    ok: bool
    why: str = ""
    at: str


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


type Level = Literal["ok", "warn", "bad", "neutral"]  # `neutral`: not known (a window that started again, no window at all)

LEVELS: tuple[Level, ...] = ("neutral", "ok", "warn", "bad")  # from the least to the worst
WARN_AT, BAD_AT = 0.75, 0.9  # the share used from which a window is to watch, then bad

type Pace = Literal["below", "on", "above", "unknown"]  # the share used against the target; `unknown`: no target

TOLERANCE = 0.05  # the share a window may stray from its target and still be `on` it
FIVE_HOURS_S, SEVEN_DAYS_S = 5 * 3600, 7 * 86400


def window_length(kind: str) -> int | None:
    """The seconds a window lasts, from its kind: five_hour, seven_day and its variants (seven_day_opus…); None for a kind not known."""
    if kind == "five_hour":
        return FIVE_HOURS_S
    return SEVEN_DAYS_S if kind.startswith("seven_day") else None


class QuotaWindow(View):
    """A window of the account's rate limit: its kind (five_hour, seven_day…), the share used (0 to 1), when it starts again, Claude
    Code's word on it (allowed, allowed_warning, rejected). `reset`: it started again since it was read, so what it holds now is not
    known. `level`: refused by Claude Code or at BAD_AT and over, bad; warned or at WARN_AT and over, warn; `neutral` when reset.
    `target`: the share that would be used now if the window were spent evenly from its start to its reset (0 to 1; None when its
    length or its reset is not known, or when reset). `pace`: the share used against it, within TOLERANCE `on`, otherwise `below` or
    `above`; `unknown` without a target."""

    kind: str
    used: float
    resets_at: str
    status: str
    reset: bool = False
    level: Level = "ok"
    target: float | None = None
    pace: Pace = "unknown"


def window_level(w: QuotaWindow) -> Level:
    if w.reset:
        return "neutral"
    if w.status == "rejected" or w.used >= BAD_AT:
        return "bad"
    return "warn" if w.status == "allowed_warning" or w.used >= WARN_AT else "ok"


def window_target(w: QuotaWindow, now: str) -> float | None:
    """The share of the window that has gone by at `now`, which is the share used if it were spent evenly; None when it cannot be told."""
    length = window_length(w.kind)
    if length is None or not w.resets_at or w.reset:
        return None
    return min(1.0, max(0.0, 1 - seconds(now, w.resets_at) / length))


def window_pace(used: float, target: float | None) -> Pace:
    if target is None:
        return "unknown"
    return "above" if used > target + TOLERANCE else "below" if used < target - TOLERANCE else "on"


class Reading(View):
    """One reading of the quota: when, its windows, and who read it: a run of a session (`run`, its name), or the probe (`probe`)."""

    seen_at: str
    windows: list[QuotaWindow]
    source: Literal["run", "probe"]
    session_name: str = ""


MODES = ("burn", "target")
PACE_KINDS = ("five_hour", "seven_day")


class Pacing(View):
    """The pace the Director asks of the quota (`Pace` is a window's state): the mode, the window it follows, when it was set (None:
    never, so burn on the seven-day window), and what it holds back (`held`, "" nothing: filled by the gate)."""

    mode: str = "burn"
    kind: str = "seven_day"
    set_at: str | None = None
    held: str = ""


class Closed(View):
    """The quota is closed (ADR 0094): a window Claude Code refused (`rejected`) has not started again. `kind`: the window, the one that
    reopens last; `until`: when it does, "" when its reset was already past when it was read (no end is known: the probe reads it again)."""

    kind: str
    until: str = ""


class Quota(View):
    """The account's quota as Debussy last read it: the newest reading of a run or of the probe (none: never read), whether it is
    fresh (read less than STALE_S ago), and how the probe last went. `closed`: a window is `rejected` and has not started again, however
    stale the reading (a refused window stays refused until its reset)."""

    reading: Reading | None = None
    level: Level = "neutral"  # the worst of the reading's windows (neutral: none)
    fresh: bool = False
    closed: Closed | None = None
    probed_at: str | None = None  # when the probe last tried
    problem: str = ""  # why it failed then; "" it read the quota
    expected: Expected = Expected()  # the account the instance expects, against the one Claude Code was last seen logged in to
    pacing: Pacing = Pacing()  # the pace the Director asked of the quota


def pacing_holds(p: Pacing, q: Quota) -> str:
    """What the pace holds back, the reason a run waits ("" nothing): in `target` mode, a fresh reading whose window the pace follows
    (the exact kind: a reading with only seven_day_opus says nothing), not started again since, and `above` its target (the pace
    `quota_of` judged with `window_pace`). A quota not read or stale lets it pass: a share only grows in a window, and the target
    catches up with time (card 109)."""
    if p.mode != "target" or q.reading is None or not q.fresh:
        return ""
    w = next((w for w in q.reading.windows if w.kind == p.kind), None)
    if w is None or w.reset or w.pace != "above" or w.target is None:
        return ""
    return f"rythme dépassé : {'5 h' if w.kind == 'five_hour' else '7 j'} à {round(w.used * 100)} % pour une cible de {round(w.target * 100)} % : en attente"


def quota_holds(q: Quota) -> str:
    """What a closed quota holds back, the reason a run waits ("" open), in any mode and on a stale reading: a window refused stays
    refused until its reset (ADR 0094, amending 0085 D4: a `rejected` reading with a reset to come is not an unknown quota). Times are UTC."""
    if q.closed is None:
        return ""
    length = "5 h" if q.closed.kind == "five_hour" else "7 j"
    until = f"repart à {q.closed.until[11:16]} UTC" if q.closed.until else "reprise inconnue"
    return f"quota atteint ({length}) : {until}"


def closed_of(windows: list[QuotaWindow], seen_at: str) -> Closed | None:
    """The quota closed by `windows`: the rejected ones not reset; it reopens with the last of them (a window with no known end,
    its reset not after the reading, closes it without an end)."""
    shut = [w for w in windows if w.status == "rejected" and not w.reset]
    if not shut:
        return None
    ending = [w for w in shut if w.resets_at > seen_at]
    if len(ending) < len(shut):  # one has no known end: the quota is closed without one
        w = next(w for w in shut if w.resets_at <= seen_at)
        return Closed(kind=w.kind)
    w = max(ending, key=lambda w: w.resets_at)
    return Closed(kind=w.kind, until=w.resets_at)


def quota_of(readings: list[Reading | None], probed_at: str | None, problem: str, now: str) -> Quota:
    """The newest of the readings, each window marked `reset` when its reset came after the reading and has passed since (a reset not
    after the reading says nothing: the guard against a loop on a refused window that never reopens), and judged (its level, its target
    and its pace); the quota's level is its worst window's, and it is closed by a refused window not reset (ADR 0094)."""
    newest = max((r for r in readings if r is not None), key=lambda r: r.seen_at, default=None)
    level: Level = "neutral"
    closed = None
    if newest is not None:
        seen = newest.seen_at
        windows = [w.model_copy(update={"reset": bool(w.resets_at) and seen < w.resets_at <= now}) for w in newest.windows]
        targets = [window_target(w, now) for w in windows]
        windows = [
            w.model_copy(update={"level": window_level(w), "target": t, "pace": window_pace(w.used, t)})
            for w, t in zip(windows, targets, strict=True)
        ]
        level = max((w.level for w in windows), key=LEVELS.index, default="neutral")
        closed = closed_of(windows, seen)
        newest = newest.model_copy(update={"windows": windows})
    fresh = newest is not None and seconds(newest.seen_at, now) < STALE_S
    return Quota(reading=newest, level=level, fresh=fresh, closed=closed, probed_at=probed_at, problem=problem)


def probe_due(q: Quota, now: str) -> bool:
    """A person looks at a stale quota and the probe has not tried for STALE_S: it reads it again (it spends a little of the quota)."""
    return not q.fresh and (q.probed_at is None or seconds(q.probed_at, now) >= STALE_S)


def seconds(since: str, now: str) -> float:
    """The seconds between two of the ledger's time stamps (UTC, to the second)."""
    return clock.seconds(since, now)


# ----------------------------------------------------------------------------------------------------------------------- history

type Period = Literal["24h", "7d", "30d"]

PERIODS: tuple[Period, ...] = ("24h", "7d", "30d")
STEP = 300  # seconds: the pass keeps one reading per slot of STEP seconds, the newest of the slot
KEEP_S = 31 * 86400  # a sample older is dropped
SPAN_S: dict[Period, int] = {"24h": 86400, "7d": 7 * 86400, "30d": 30 * 86400}
BUCKET_S: dict[Period, int] = {"24h": STEP, "7d": 1800, "30d": 3600}  # seconds a point of the period gathers


@dataclass(frozen=True)
class Sample:
    """A window as a reading saw it, kept for the history: when it was read, which window, its share used, when it starts again."""

    at: str
    kind: str
    used: float
    resets_at: str


class QuotaPoint(View):
    """A window at one point of the history: the newest reading of its bucket. `restarted`: the window started again since the point
    before (that one's reset has passed), so a line does not join them."""

    at: str
    used: float
    restarted: bool = False


class QuotaSeries(View):
    kind: str
    points: list[QuotaPoint]


class QuotaHistory(View):
    """The quota over a period, from `start` to `end` (now): a series per window, at most a point per `step` seconds; `since`, the
    oldest reading kept in it (None: none yet)."""

    period: Period
    step: int
    start: str
    end: str
    since: str | None
    series: list[QuotaSeries]


class QuotaSampled(View):
    """What the pass did: a reading kept, read at `at` (empty: none newer than the last kept), and how many old samples it dropped."""

    at: str = ""
    pruned: int = 0


def checked_period(period: str) -> Period:
    for p in PERIODS:
        if p == period:
            return p
    raise invalid("PERIOD", f"période inconnue : {period} (attendu : {', '.join(PERIODS)})")


def slot(at: str, width: int = STEP) -> int:
    """The slot of `width` seconds `at` falls in: the pass keeps one reading per slot of STEP seconds; a point of the history is
    a bucket of BUCKET_S[period]."""
    return int(clock.instant(at).timestamp()) // width


def before(now: str, s: int) -> str:
    """The time stamp `s` seconds before `now`."""
    return clock.shifted(now, -s)


def history(samples: Sequence[Sample], period: Period, now: str) -> QuotaHistory:
    """The samples of the period before `now`, a series per window (by kind), each the newest reading of each bucket of
    BUCKET_S[period] seconds, oldest first."""
    width, start = BUCKET_S[period], before(now, SPAN_S[period])
    kept = sorted((s for s in samples if start <= s.at <= now), key=lambda s: s.at)
    newest = {(s.kind, slot(s.at, width)): s for s in kept}  # the newest of a bucket wins
    series = []
    for kind in sorted({k for k, _ in newest}):
        points, prior = [], None
        for b in sorted(b for k, b in newest if k == kind):
            s = newest[kind, b]
            restarted = prior is not None and prior.resets_at != "" and prior.resets_at <= s.at
            points.append(QuotaPoint(at=s.at, used=s.used, restarted=restarted))
            prior = s
        series.append(QuotaSeries(kind=kind, points=points))
    return QuotaHistory(period=period, step=width, start=start, end=now, since=kept[0].at if kept else None, series=series)
