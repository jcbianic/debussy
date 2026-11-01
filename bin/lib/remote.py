"""remote — the pure rule of the console's remote access and login session (proposal 2026-10-31-d11).

A client off loopback and off LAN_NET is remote (bin/console client(), the
Freebox's WireGuard VPN). No opening ceremony, no idle closing, no delay, no
time window: an authorised device gets in at any hour, then logs in; the
login's session is the guard and lasts CONSOLE_SESSION_H.
  verdict(remote, device, cut) → "" (admitted), "unknown" (not an authorised
            device) or "closed" (the Director's cut: operating/REMOTE_HOLD,
            Discord `REMOTE OFF` or « Couper », until Discord `REMOTE ON` or
            « Rouvrir » on the LAN). A local client is always admitted here.
  session_hours(raw) → CONSOLE_SESSION_H (guildery.conf): a whole number of
            hours ≥ 1; anything else, SESSION_H.
  session_live(exp, now, max_s) → a signed session's expiry is in force: after
            now and at most max_s ahead, so a cookie signed for longer (the 90
            days before this proposal) is refused, whatever its signature.
Checked by tests/lib/test_remote.py (bin/test).
"""
import re

SESSION_H = 6   # hours: CONSOLE_SESSION_H's default


def verdict(remote: bool, device: bool, cut: bool) -> str:
    if not remote:
        return ""
    if not device:
        return "unknown"
    return "closed" if cut else ""


def session_hours(raw) -> int:
    s = raw.strip() if isinstance(raw, str) else ""
    return int(s) if re.fullmatch(r"[0-9]+", s) and int(s) >= 1 else SESSION_H


def session_live(exp: int, now: float, max_s: int) -> bool:
    return now < exp <= now + max_s
