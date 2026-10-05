"""remote — when the console's remote access opens and closes (improve-2026-10-05-d7).

operating/remote.json (0600, written by bin/console from Réglages › Accès
distant on the LAN): {idle_min, window, by, at}, over guildery.conf's
REMOTE_IDLE_MIN.
  idle_min  5–720: the access closes this long after the last remote request.
  window    null, or {start: "HH:MM", end: "HH:MM", days: [1..7]} in Paris time
            (1 = Monday), the day being the one the window starts on; end
            before start: the window runs past midnight.
settings(raw, conf_idle) → {idle_min, window}: a file that is missing, not an
object or with any field it refuses gives today's behaviour exactly (conf_idle,
no window): the door stays closed by default.

remote_due(now, cfg, state) → "open", "close" or None, the decision of the
console's pass (Remote.tick):
  - in the window: open unless the access already is or was closed by hand
    during this window (state["held"] == its key: hold until the next one);
    never closed for idleness;
  - out of it (and after its end): closed idle_min after the last use, so that
    the end of the window never cuts it mid-use.
Checked by tests/lib/test_remote.py (bin/test).
"""
import re
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

PARIS = ZoneInfo("Europe/Paris")
IDLE_MIN, IDLE_MAX = 5, 720
_HM = re.compile(r"([01]\d|2[0-3]):([0-5]\d)")


def idle_min(v) -> int:
    """Minutes 5–720; else ValueError."""
    if isinstance(v, bool) or not isinstance(v, int) or not IDLE_MIN <= v <= IDLE_MAX:
        raise ValueError(f"délai entre {IDLE_MIN} et {IDLE_MAX} min attendu")
    return v


def window(v) -> dict | None:
    """None, or {start, end, days} checked and normalised (days sorted, unique); else ValueError."""
    if v is None:
        return None
    if not isinstance(v, dict):
        raise ValueError("plage horaire : {start, end, days} attendu")
    start, end, days = v.get("start"), v.get("end"), v.get("days")
    for hm in (start, end):
        if not isinstance(hm, str) or not _HM.fullmatch(hm):
            raise ValueError("plage horaire : heures HH:MM attendues")
    if start == end:
        raise ValueError("plage horaire : début et fin identiques")
    if not isinstance(days, list) or not days or \
            any(isinstance(d, bool) or not isinstance(d, int) or not 1 <= d <= 7 for d in days):
        raise ValueError("plage horaire : au moins un jour, de 1 (lundi) à 7 (dimanche)")
    return {"start": start, "end": end, "days": sorted(set(days))}


def settings(raw, conf_idle: int) -> dict:
    """operating/remote.json's content (parsed JSON, or None when missing or
    unreadable) → {idle_min, window}; anything refused: {conf_idle, None}."""
    try:
        if not isinstance(raw, dict):
            raise ValueError
        return {"idle_min": idle_min(raw["idle_min"]) if "idle_min" in raw else conf_idle,
                "window": window(raw.get("window"))}
    except ValueError:
        return {"idle_min": conf_idle, "window": None}


def _minutes(hm: str) -> int:
    return int(hm[:2]) * 60 + int(hm[3:])


def occurrence(now: datetime, win: dict | None) -> tuple[datetime, datetime] | None:
    """The window's occurrence `now` (aware) falls in: (start, end) in Paris
    time; None out of it or without a window."""
    if not win:
        return None
    local = now.astimezone(PARIS)
    s, e, m = _minutes(win["start"]), _minutes(win["end"]), local.hour * 60 + local.minute
    today, days = local.date(), win["days"]
    if s < e:
        day = today if local.isoweekday() in days and s <= m < e else None
    elif local.isoweekday() in days and m >= s:
        day = today
    else:
        yesterday = today - timedelta(days=1)
        day = yesterday if yesterday.isoweekday() in days and m < e else None
    if day is None:
        return None
    start = datetime.combine(day, time(s // 60, s % 60), PARIS)
    end = datetime.combine(day + timedelta(days=0 if s < e else 1), time(e // 60, e % 60), PARIS)
    return start, end


def hold(now: datetime, cfg: dict) -> str | None:
    """The key of the window occurrence `now` falls in (its start, Paris
    "YYYY-MM-DDTHH:MM"): a closing by hand then holds until the next one."""
    occ = occurrence(now, cfg.get("window"))
    return occ and occ[0].strftime("%Y-%m-%dT%H:%M")


def remote_due(now: datetime, cfg: dict, state: dict) -> str | None:
    """"open", "close" or None. cfg: settings(); state: {on: REMOTE_ON exists,
    activity: the last use or opening (epoch), held: hold() of a closing by
    hand, or None}."""
    key = hold(now, cfg)
    if key:
        return None if state["on"] or state.get("held") == key else "open"
    if state["on"] and now.timestamp() - state["activity"] > cfg["idle_min"] * 60:
        return "close"
    return None


def closes_at(now: datetime, cfg: dict, activity: float) -> tuple[float, str]:
    """When an open access closes, and why: (the window's end, "window") in the
    window, else (activity + idle_min, "idle")."""
    occ = occurrence(now, cfg.get("window"))
    return (occ[1].timestamp(), "window") if occ else (activity + cfg["idle_min"] * 60, "idle")
