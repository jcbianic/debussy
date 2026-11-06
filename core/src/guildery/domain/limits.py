"""limits: every "may this start now?" question of the Guildery, answered from a snapshot.

Pure: no file is read, no clock is asked. The caller fills a `Snapshot` (the flag
files present under operating/ and runtime/, the quota reading, the budget
instruction, the lists of guildery.conf, the time) and asks:

  allow(action, snapshot) -> Allowed | Refused(reason)
      may this action start (a session, a tick, a drive wake, an improve job, a
      module's step, a Discord post, a remote login)?
  pace(snapshot) -> Pace
      the weekly pacing on the real quota, what `bin/usage check` answers (Pace.rc).
  is_worker(role, thread, departments) -> bool
      a chantier, not the Guildery's own upkeep.
  is_supervisor(role) -> bool
      a task-master, the Board Master or a dispatcher: upkeep, paused first.
  hardstop(snapshot) -> bool
      the weekly quota is at or over its hard threshold: bin/tick writes
      runtime/quota.hardstop then.
  budget_alert(cost_usd, alert_usd, alerted) -> bool
      a session past its alert amount, told once (bin/guildery's watcher).
  flag_refusal(flag, motif) -> Refused
      the refusal a held flag file gives (the one text every caller logs or answers).

Where the rules come from (bash, to be ported onto this): bin/tick steps 3-4,
bin/spawn-drain, bin/guildery spawn, bin/usage check, guildery.conf (budget
instruction, MODULES_OFF, thresholds).

Strictest wins where two copies differed: a queued start (bin/spawn-drain) never
takes PAUSE_ALLOW nor QUOTA_UNKNOWN_ALLOW, bin/guildery's own spawn does.
"""
import math
import re
from dataclasses import dataclass, field
from typing import Mapping, Optional, Tuple, Union

# Flag -> file, relative to the Guildery's home. The only place the names live.
FLAG_FILES = {
    "PAUSE": "operating/PAUSE",              # kill-switch: nothing new starts
    "HARDSTOP": "runtime/quota.hardstop",    # written by the tick at the weekly hard stop
    "NO_BUILD": "operating/NO_BUILD",        # no chantier (worker) starts
    "NO_IMPROVE": "operating/NO_IMPROVE",    # no self-improvement runs
    "DISCORD_OFF": "operating/DISCORD_OFF",  # nothing is posted to Discord
    "REMOTE_HOLD": "operating/REMOTE_HOLD",  # remote console access cut
}
# Modules a MODULES_OFF list can switch off (guildery.conf).
MODULES = ("verify", "release-watch", "stacks", "discord", "publish")

WEEK_S = 7 * 24 * 3600
GUILDERY = "self"   # the Guildery's own board: a card's journal context '' (or anything but a plain slug) is this
# Roles that are the Guildery's own upkeep, not chantiers (bin/guildery is_worker).
_UPKEEP_PREFIXES = ("brief-", "card-", "compact-", "improve-", "summary-")   # summary-<v>: the console's release summaries, never queued behind a chantier
_UPKEEP_ROLES = ("governor", "committee")
# Supervisors (tm-<board>-<n>, boardmaster, dispatch-<board>): upkeep, held by NO_IMPROVE and PAUSE (PAUSE_ALLOW never
# lifts them), and paused before any card-* run under quota pressure (_supervisor).
_SUPERVISOR_PREFIXES = ("tm-", "boardmaster", "dispatch-")


@dataclass(frozen=True)
class Quota:
    """One reading of the weekly and 5-hour quota (bin/usage's cache). Times are epoch seconds."""
    week_used: float            # % of the week used
    resets_at: float            # when the week resets
    fetched_at: float           # when the reading was taken
    five_hour_used: Optional[float] = None


@dataclass(frozen=True)
class Limits:
    """guildery.conf's thresholds, before the Director's budget instruction."""
    weekly_hard_pct: float = 95.0
    five_hour_hold_pct: float = 90.0
    five_hour_frugal_pct: float = 40.0
    stale_s: int = 3600              # a reading older than this is no reading
    pace_until: Optional[float] = None   # epoch: pace the week as if it ended then


@dataclass(frozen=True)
class Level:
    """One level (week or five_hour) of operating/budget.json: mode burn|frugal, valid until `until` (epoch)."""
    mode: str
    until: float
    cap_pct: Optional[float] = None


@dataclass(frozen=True)
class Budget:
    week: Optional[Level] = None
    five_hour: Optional[Level] = None


@dataclass(frozen=True)
class Snapshot:
    """Everything the rules read. `flags` maps a flag name (FLAG_FILES) present to the first
    line of its file (its motif, "" when empty); an absent flag is simply not a key."""
    now: float
    flags: Mapping[str, str] = field(default_factory=dict)
    quota: Optional[Quota] = None
    limits: Limits = field(default_factory=Limits)
    budget: Budget = field(default_factory=Budget)
    modules_off: frozenset = frozenset()
    pause_allow: Tuple[str, ...] = ()           # role prefixes (and `thread`) a PAUSE lets through
    quota_unknown_allow: Tuple[str, ...] = ()   # same, with the quota unknown
    departments: frozenset = frozenset()        # roster ids: a dept-<id> role is a head, not a chantier


@dataclass(frozen=True)
class Action:
    """What the caller wants to start. kind:
      spawn     a session (role, thread; force / force_unknown as on the command line;
                queued: the start comes from the spawn queue, bin/spawn-drain)
      tick      a tick pass at its step 3-4 (PAUSE, hard stop, quota)
      drive     a drive wake (the governor woken for the pipeline)
      improve   a weekly compaction (name says which)
      module    a module's step (name: one of MODULES)
      discord   a Discord post
      remote    a remote console login"""
    kind: str
    role: str = ""
    thread: str = ""
    name: str = ""
    force: bool = False
    force_unknown: bool = False
    queued: bool = False
    board: str = GUILDERY   # a card-<id> spawn: the board of its journal context (board_of); NO_IMPROVE holds only the Guildery's


@dataclass(frozen=True)
class Allowed:
    pass


@dataclass(frozen=True)
class Refused:
    """reason: one line for the log or the refusal; cause: what holds (a FLAG_FILES name,
    quota-unknown, five-hour, ahead-of-pace, quota-hard, module-off, budget-frugal)."""
    reason: str
    cause: str


Verdict = Union[Allowed, Refused]


@dataclass(frozen=True)
class Pace:
    """The quota's pacing. verdict: ok | ahead | hold (5-hour window) | hard | unknown."""
    verdict: str
    week_used: float = 0.0
    allowance: float = 0.0       # % of the week available now
    elapsed_h: float = 0.0
    hours_left: float = 0.0
    pace_h: float = 168.0

    @property
    def rc(self) -> int:
        """`bin/usage check`'s exit code: 0 ok, 1 ahead of pace, 2 5-hour window full, 3 hard cap, 4 unknown."""
        return {"ok": 0, "ahead": 1, "hold": 2, "hard": 3, "unknown": 4}[self.verdict]


# ---------------------------------------------------------------- public

def allow(action: Action, snap: Snapshot) -> Verdict:
    """Whether `action` may start now, or why not (the first reason that holds)."""
    refusal = _RULES.get(action.kind, _unknown_kind)(action, snap)
    return refusal if refusal is not None else Allowed()


def pace(snap: Snapshot) -> Pace:
    """The weekly pacing on the real quota (bin/usage check). The allowance leads by a day:
    (elapsed hours + 24) / week hours of the week, capped at 100, to a tenth."""
    q = snap.quota
    if q is None or snap.now - q.fetched_at >= snap.limits.stale_s:
        return Pace("unknown")
    eff = _effective(snap)
    start = q.resets_at - WEEK_S
    elapsed_h = (snap.now - start) / 3600
    pu = snap.limits.pace_until
    week_h = (pu - start) / 3600 if pu is not None and start < pu <= q.resets_at else 168.0
    allowance = _tenth(min(100.0, (elapsed_h + 24) / week_h * 100))
    base = dict(week_used=q.week_used, allowance=allowance, elapsed_h=_tenth(elapsed_h),
                hours_left=_tenth(max(0.0, (q.resets_at - snap.now) / 3600)), pace_h=_tenth(week_h))
    if q.week_used >= eff.weekly_hard_pct:
        return Pace("hard", **base)
    if (q.five_hour_used or 0) >= eff.five_hour_hold_pct:
        return Pace("hold", **base)
    if eff.no_pace:
        return Pace("ok", **base)
    return Pace("ahead" if q.week_used > allowance else "ok", **base)


def is_worker(role: str, thread: str, departments) -> bool:
    """A chantier (worker): what the drive caps; the record's `worker` (bin/guildery is_worker)."""
    return _is_worker(role, thread, departments)


def is_supervisor(role: str) -> bool:
    """A supervisor of orchestrated cards: a task-master, the Board Master or a dispatcher."""
    return role.startswith(_SUPERVISOR_PREFIXES)


def hardstop(snap: Snapshot) -> bool:
    """The weekly quota is at or over its hard threshold (the Director's budget included)."""
    return pace(snap).verdict == "hard"


def budget_alert(cost_usd: float, alert_usd: Optional[float], alerted: bool) -> bool:
    """A session past its alert amount that has not been told yet (it is told once, the run goes on)."""
    return alert_usd is not None and not alerted and cost_usd > alert_usd


# ---------------------------------------------------------------- the Director's budget instruction

@dataclass(frozen=True)
class _Effective:
    weekly_hard_pct: float
    five_hour_hold_pct: float
    no_pace: bool
    drive_suspended: bool


def _live(level: Optional[Level], now: float) -> Optional[Level]:
    return level if level is not None and level.until > now else None


def _effective(snap: Snapshot) -> _Effective:
    """guildery.conf's budget section: burn the week = no weekly pace and a hard stop at 99, frugal week =
    its cap as the hard stop and no drive wake, frugal window = hold at its cap, never looser than the base."""
    lim = snap.limits
    week, five = _live(snap.budget.week, snap.now), _live(snap.budget.five_hour, snap.now)
    hard, hold, no_pace = lim.weekly_hard_pct, lim.five_hour_hold_pct, False
    if week is not None and week.mode == "burn":
        no_pace, hard = True, 99.0
    elif week is not None and week.mode == "frugal" and week.cap_pct is not None:
        hard = week.cap_pct
    if five is not None and five.mode == "frugal":
        cap = five.cap_pct if five.cap_pct is not None else lim.five_hour_frugal_pct
        hold = min(cap, hold)
    return _Effective(hard, hold, no_pace, week is not None and week.mode == "frugal")


# ---------------------------------------------------------------- rules, one per action kind

def _is_worker(role: str, thread: str, departments) -> bool:
    """A chantier: everything but the Guildery's upkeep (conversation turns, governor, department
    heads, committee, briefs, compaction, improve-*, card-*). bin/guildery is_worker."""
    if thread or role in _UPKEEP_ROLES or role.startswith(_UPKEEP_PREFIXES) or is_supervisor(role):
        return False
    return not (role.startswith("dept-") and role[5:] in departments)


def _listed(allow_list, role: str, thread: str) -> bool:
    """PAUSE_ALLOW / QUOTA_UNKNOWN_ALLOW: a prefix of the role, or `thread` for any conversation turn."""
    return any(role.startswith(p) or (p == "thread" and bool(thread)) for p in allow_list)


_FLAG_REASONS = {
    "PAUSE": "operating/PAUSE",
    "HARDSTOP": "quota hard-stop (runtime/quota.hardstop)",
    "NO_BUILD": "chantiers off (operating/NO_BUILD)",
    "NO_IMPROVE": "auto-amélioration en pause (operating/NO_IMPROVE)",   # + " : <motif>"
    "DISCORD_OFF": "Discord off (operating/DISCORD_OFF)",
    "REMOTE_HOLD": "remote access cut (operating/REMOTE_HOLD)",
}


def flag_refusal(flag: str, motif: str = "") -> Refused:
    """The refusal a held flag gives (FLAG_FILES name); NO_IMPROVE carries the file's motif."""
    reason = _FLAG_REASONS[flag]
    motif = motif.strip()
    if flag == "NO_IMPROVE" and motif:
        reason += f" : {motif}"
    return Refused(reason, flag)


def _held(snap: Snapshot, flag: str) -> Optional[Refused]:
    return flag_refusal(flag, snap.flags[flag]) if flag in snap.flags else None


def _improve_off(snap: Snapshot) -> Optional[Refused]:
    return _held(snap, "NO_IMPROVE")


def board_of(context) -> str:
    """The board of a card's journal context: a plain [a-z0-9]+ slug is that product's board; '', None, anything else
    (unreadable, invalid) is the Guildery's, so a doubt keeps the card held."""
    return context if isinstance(context, str) and re.fullmatch(r"[a-z0-9]+", context) else GUILDERY


def improve_held(flags: Mapping[str, str], context) -> Optional[Refused]:
    """NO_IMPROVE's refusal for a card of this context, None when its board is not the Guildery's."""
    if board_of(context) != GUILDERY:
        return None
    return flag_refusal("NO_IMPROVE", flags["NO_IMPROVE"]) if "NO_IMPROVE" in flags else None


def _build_off(snap: Snapshot) -> Optional[Refused]:
    return _held(snap, "NO_BUILD")


def _paused(snap: Snapshot) -> Optional[Refused]:
    return _held(snap, "PAUSE")


def _hardstop_file(snap: Snapshot) -> Optional[Refused]:
    return _held(snap, "HARDSTOP")


def _quota(p: Pace) -> Optional[Refused]:
    """The refusal of a non-ok reading, other than being ahead of pace (the callers treat that apart)."""
    if p.verdict == "hard":
        return Refused("weekly quota hard cap", "quota-hard")
    if p.verdict == "hold":
        return Refused("5-hour window over its hold threshold", "five-hour")
    if p.verdict == "unknown":
        return Refused("quota unknown (no reading, or one over an hour old)", "quota-unknown")
    return None


_SELF_PREFIXES = ("improve-", "card-")   # the Guildery improving itself: held by NO_IMPROVE (card-<id>: an orchestrated card's session)


def _supervisor(snap: Snapshot) -> Optional[Refused]:
    """A supervisor is paused first: NO_IMPROVE, PAUSE (no allow list), the hard stop, then any non-ok reading,
    ahead of pace and a five-hour window at FIVE_HOUR_FRUGAL_PCT included; no force, no allow list lifts it."""
    r = _improve_off(snap) or _paused(snap) or _hardstop_file(snap)
    if r:
        return r
    p = pace(snap)
    r = _quota(p)
    if r:
        return r
    if p.verdict == "ahead":
        return Refused("ahead of the weekly pace (supervisors are paused first)", "ahead-of-pace")
    five = snap.quota.five_hour_used if snap.quota else None
    if five is not None and five >= snap.limits.five_hour_frugal_pct:
        return Refused("5-hour window at its frugal threshold (supervisors are paused first)", "five-hour-frugal")
    return None


def _spawn(a: Action, snap: Snapshot) -> Optional[Refused]:
    if not a.thread and is_supervisor(a.role):
        return _supervisor(snap)
    worker = _is_worker(a.role, a.thread, snap.departments)
    if worker:
        r = _build_off(snap)
        if r:
            return r
    if a.role.startswith(_SELF_PREFIXES):
        r = improve_held(snap.flags, a.board) if a.role.startswith("card-") else _improve_off(snap)
        if r:
            return r
    if "PAUSE" in snap.flags and (a.queued or not _listed(snap.pause_allow, a.role, a.thread)):
        return _paused(snap)
    r = _hardstop_file(snap)
    if r:
        return r
    p = pace(snap)
    r = _quota(p)
    if r is not None:
        if r.cause == "quota-unknown" and not a.queued and (
                a.force_unknown or _listed(snap.quota_unknown_allow, a.role, a.thread)):
            return None
        if r.cause == "quota-hard" or r.cause == "quota-unknown" or not a.force or a.queued:
            return r
        return None
    if p.verdict == "ahead" and (a.queued or not a.force):
        return Refused("ahead of the weekly pace", "ahead-of-pace")
    return None


def _tick(a: Action, snap: Snapshot) -> Optional[Refused]:
    r = _paused(snap) or _hardstop_file(snap) or _quota(pace(snap))
    if r is not None and r.cause == "quota-unknown" and snap.quota_unknown_allow:
        return None   # only what QUOTA_UNKNOWN_ALLOW admits runs (the tick sorts role by role at 4b)
    return r


def _drive(a: Action, snap: Snapshot) -> Optional[Refused]:
    r = _build_off(snap)
    if r:
        return r
    if _effective(snap).drive_suspended:
        return Refused("no drive wake: the week is frugal (budget instruction)", "budget-frugal")
    if pace(snap).verdict == "ahead":
        return Refused("no drive wake: ahead of weekly pace", "ahead-of-pace")
    return None


def _improve(a: Action, snap: Snapshot) -> Optional[Refused]:
    return _improve_off(snap)


def _module(a: Action, snap: Snapshot) -> Optional[Refused]:
    if a.name in snap.modules_off:
        return Refused(f"module {a.name} off (MODULES_OFF)", "module-off")
    return None


def _discord(a: Action, snap: Snapshot) -> Optional[Refused]:
    r = _held(snap, "DISCORD_OFF")
    if r:
        return r
    return _module(Action("module", name="discord"), snap)


def _remote(a: Action, snap: Snapshot) -> Optional[Refused]:
    return _held(snap, "REMOTE_HOLD")


def _unknown_kind(a: Action, snap: Snapshot) -> Optional[Refused]:
    return Refused(f"unknown action kind {a.kind!r}", "unknown-action")


_RULES = {"spawn": _spawn, "tick": _tick, "drive": _drive, "improve": _improve,
          "module": _module, "discord": _discord, "remote": _remote}


def _tenth(x: float) -> float:
    return math.floor(x * 10 + 0.5) / 10
