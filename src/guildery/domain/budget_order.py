"""budget_order: the Director's budget instruction (operating/budget.json), as the console gives it and as the file keeps it.
Pure: time is a parameter, nothing is read or written here.

Two independent levels (`week`, `five_hour`), each `burn`, `frugal` or `normal`, a burn or frugal one with its own deadline
(`until`, in the future, 8 days at most) and a frugal one with an optional cap in %; plus, for a burn, the worker pool
(`max_workers`) and a note. `guildery.conf` reads the file (`Settings._budget`); the governor gets the same instruction as a message.

  parse(week, five_hour, max_workers, note, now) -> Order   the request, checked (`Invalid` otherwise); the console's own
                                                           words: `{mode, until, capPct}`, `maxWorkers`
  Order.document(now) -> dict | None                       the file's content, None when everything is normal (the file goes)
  Order.brief(now, pool, improve) -> str                   the message to the governor
  Order.tags() -> str                                      `week=burn five_hour=frugal`, the message's `budget` header
  read(doc, now) -> Standing | None                        what the file says, each level active or expired at `now`
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

from guildery.domain import moment
from guildery.domain.moment import PARIS

MODES = ("burn", "frugal", "normal")
LEVELS = ("week", "five_hour")
MAX_NOTE = 1000
MAX_WORKERS = 24
MAX_DAYS = 8   # a deadline is at most this far ahead
LABELS = {"week": {"burn": "on consomme la semaine (plus de rythme hebdo, arrêt à 99 %)",
                   "frugal": "économe : pas de drive, seulement répondre", "normal": "rythme normal"},
          "five_hour": {"burn": "on consomme la fenêtre", "frugal": "on garde la fenêtre", "normal": "règles normales"}}
NAMES = {"week": "Semaine", "five_hour": "Fenêtre de 5 h"}
BY = "director via console"


class Invalid(ValueError):
    """A request the rules refuse: `message` is the sentence for the Director, `field` the one of the request it is about (None:
    the request as a whole)."""

    def __init__(self, message: str, field: Optional[str] = None):
        super().__init__(message)
        self.message, self.field = message, field


@dataclass(frozen=True)
class Level:
    """One level. `until`: an aware datetime (None for normal); `active`: only read back from the file (the deadline is ahead)."""
    mode: str = "normal"
    until: Optional[datetime] = None
    cap_pct: Optional[int] = None
    active: bool = False


@dataclass(frozen=True)
class Order:
    week: Level = Level()
    five_hour: Level = Level()
    max_workers: Optional[int] = None
    note: str = ""

    def levels(self) -> "tuple[tuple[str, Level], ...]":
        return (("week", self.week), ("five_hour", self.five_hour))

    def document(self, now: datetime) -> dict | None:
        """The v1's operating/budget.json (`guildery.conf` reads it: the same figures for every script); None when both levels are
        normal. `max_workers` only counts for a burn."""
        doc: dict[str, Any] = {}
        for k, lv in self.levels():
            if lv.mode == "normal":
                continue
            doc[k] = {"mode": lv.mode, "until": moment.z(lv.until)}
            if lv.mode == "frugal" and lv.cap_pct is not None:
                doc[k]["cap_pct"] = max(1, min(lv.cap_pct, 99))
        if not doc:
            return None
        if any(v["mode"] == "burn" for v in doc.values()) and self.max_workers is not None:
            doc["max_workers"] = max(1, min(self.max_workers, MAX_WORKERS))
        return doc | {"note": self.note, "by": BY, "at": now.astimezone(PARIS).isoformat(timespec="seconds")}

    def brief(self, now: datetime, pool: int, improve: int) -> str:
        """The instruction as the governor reads it. `pool`: guildery.conf's POOL_SET (a burn's max_workers overrides it),
        `improve`: IMPROVE_SET, the sessions reserved to the self-improvement."""
        lines = []
        for k, lv in self.levels():
            name = NAMES[k]
            if lv.mode == "normal":
                lines.append(f"- {name} : {LABELS[k]['normal']}.")
                continue
            cap = f", plafond {max(1, min(lv.cap_pct, 99))} %" if lv.mode == "frugal" and lv.cap_pct is not None else ""
            lines.append(f"- {name} jusqu'à {lv.until.astimezone(PARIS).strftime('%a %d %H:%M')} (Paris) : {LABELS[k][lv.mode]}{cap}.")
        doc = self.document(now)
        burn = any(lv.mode == "burn" for _, lv in self.levels())
        body = ("**Consigne budget** (guildery.conf) :\n" + "\n".join(lines)) if doc else \
            "**Budget : retour au rythme normal** (guildery.conf), semaine et fenêtre de 5 h."
        if burn and self.week.mode != "frugal":
            size = doc["max_workers"] if "max_workers" in doc else pool
            body += (f"\n\nDrive à chaque battement, pool global de {size} sessions (chantiers et auto-amélioration,"
                     f" dont {min(improve, size - 1)} réservées à l'auto-amélioration)"
                     + ("" if self.week.mode == "burn" else ", tant que la semaine reste dans le rythme") + "."
                     " Mets du travail en route dès maintenant (governor.md § Drive) et dis-moi ce que tu lances.")
        elif self.week.mode == "frugal":
            body += "\n\nPas de nouveau chantier de toi-même ; réponds seulement à mes messages."
        if self.note:
            body += f"\n\nNote : {self.note}"
        return body

    def tags(self) -> str:
        return " ".join(f"{k}={lv.mode}" for k, lv in self.levels())


@dataclass(frozen=True)
class Standing:
    """What operating/budget.json says now: `week`/`five_hour` None when the file has no valid level for it."""
    week: Optional[Level]
    five_hour: Optional[Level]
    max_workers: Optional[int]
    note: Optional[str]
    by: Optional[str]
    at: Optional[datetime]


def parse(week: Any, five_hour: Any, max_workers: Any, note: Any, now: datetime) -> Order:
    """The request of the console (`week`, `five_hour`: None or `{mode, until, capPct}`; a level left out is normal: the request
    says the whole state wanted). `Invalid` for the first thing wrong: the shapes first, then the deadlines."""
    asks = {"week": _ask(week, "week"), "five_hour": _ask(five_hour, "five_hour")}
    if not isinstance(note, str) or len(note.strip()) > MAX_NOTE:
        raise Invalid(f"note : {MAX_NOTE} caractères au plus", "note")
    if max_workers is not None and (isinstance(max_workers, bool) or not isinstance(max_workers, int) or not 1 <= max_workers <= MAX_WORKERS):
        raise Invalid(f"maxWorkers : un entier de 1 à {MAX_WORKERS}", "maxWorkers")
    levels = {}
    for k, a in asks.items():
        if a["mode"] == "normal":
            levels[k] = Level()
            continue
        until = moment.parse(a["until"])
        if until is None or until <= now or until > now + timedelta(days=MAX_DAYS):
            raise Invalid(f"échéance invalide pour « {NAMES[k]} » (dans le futur, {MAX_DAYS} jours au plus)")
        levels[k] = Level(a["mode"], until.astimezone(timezone.utc), a.get("cap_pct"))
    return Order(levels["week"], levels["five_hour"], max_workers, note.strip())


def _ask(raw: Any, key: str) -> dict:
    """One level of the request, its shape checked: `{mode, until?, cap_pct?}` (the `until` still a string)."""
    if raw is None:
        return {"mode": "normal"}
    if not isinstance(raw, dict):
        raise Invalid(f"{key} : un objet {{mode, until, capPct}}", key)
    extra = sorted(set(raw) - {"mode", "until", "capPct"})
    if extra:
        raise Invalid(f"champ inconnu : {key}.{extra[0]}", key)
    mode = raw.get("mode", "normal")
    if mode not in MODES:
        raise Invalid(f"{key}.mode : burn, frugal ou normal", key)
    if mode == "normal":
        if len(raw) > 1:
            raise Invalid(f"{key} : normal n'a ni échéance ni plafond", key)
        return {"mode": "normal"}
    until = raw.get("until")
    if not isinstance(until, str) or not until.strip() or len(until) > 40:
        raise Invalid(f"{key}.until : une échéance (date ISO) est requise", key)
    out = {"mode": mode, "until": until.strip()}
    cap = raw.get("capPct")
    if cap is not None:
        if mode != "frugal":
            raise Invalid(f"{key}.capPct : seulement pour « économe »", key)
        if isinstance(cap, bool) or not isinstance(cap, int) or not 1 <= cap <= 99:
            raise Invalid(f"{key}.capPct : un entier de 1 à 99", key)
        out["cap_pct"] = cap
    return out


def read(doc: Any, now: datetime) -> Standing | None:
    """operating/budget.json (`doc`, parsed) at `now`: each level is active until its deadline, an expired one stays (as expired)."""
    if not isinstance(doc, dict):
        return None

    def level(k: str) -> Level | None:
        lv = doc.get(k)
        if not isinstance(lv, dict) or lv.get("mode") not in MODES:
            return None
        until = moment.parse(lv["until"]) if lv.get("until") else None
        cap = lv.get("cap_pct")
        return Level(lv["mode"], until, cap if isinstance(cap, int) else None, bool(until and until > now))
    workers = doc.get("max_workers")
    return Standing(level("week"), level("five_hour"), workers if isinstance(workers, int) else None,
                    doc.get("note") or None, doc.get("by") or None, moment.parse(doc["at"]) if doc.get("at") else None)
