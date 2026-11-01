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
  login_wait(tries, now) → the seconds an address waits before its next login
            try (0: it may try): LOGIN_FAILS failed tries within the last
            LOGIN_WINDOW_S seconds, sliding, lock it until the oldest of them
            leaves the window (proposal 2026-11-01-d7).
  LoginTries → those tries per address, in memory (a restart forgets them),
            thread-safe: wait(ip, now), add(ip, now) (a try is written before
            the password is hashed, so parallel requests are counted), clear(ip)
            (a login.ok).
Checked by tests/lib/test_remote.py (bin/test).
"""
import math
import re
import threading

SESSION_H = 6   # hours: CONSOLE_SESSION_H's default
LOGIN_FAILS = 5        # failed logins per address…
LOGIN_WINDOW_S = 900   # …within these seconds (sliding) lock it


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


def login_wait(tries, now: float, fails: int = LOGIN_FAILS, window: int = LOGIN_WINDOW_S) -> int:
    live = sorted(t for t in tries if now - window < t <= now)
    if len(live) < fails:
        return 0
    return max(1, math.ceil(live[len(live) - fails] + window - now))


class LoginTries:
    def __init__(self, fails: int = LOGIN_FAILS, window: int = LOGIN_WINDOW_S):
        self.fails, self.window = fails, window
        self._tries: dict[str, list[float]] = {}
        self._lock = threading.Lock()

    def wait(self, ip: str, now: float) -> int:
        with self._lock:
            live = [t for t in self._tries.get(ip, ()) if now - self.window < t <= now]
            if live:
                self._tries[ip] = live
            else:
                self._tries.pop(ip, None)   # an address seen once does not stay in memory
            return login_wait(live, now, self.fails, self.window)

    def add(self, ip: str, now: float) -> None:
        with self._lock:
            for k in [k for k, ts in self._tries.items() if k != ip and max(ts) <= now - self.window]:
                del self._tries[k]   # the addresses done trying: the table stays as small as the ones trying
            self._tries.setdefault(ip, []).append(now)

    def clear(self, ip: str) -> None:
        with self._lock:
            self._tries.pop(ip, None)
