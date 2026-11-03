"""access: who may talk to the console, and the login that lets them in (console2/MAPPING.md § 17).

The admission rules of bin/console (`console_hosts`, `client`, `devices`, `Remote.allowed`) and bin/lib/remote.py as
one framework-free module: the HTTP layer (the gateway) turns a request into `Request` facts, asks `admit`, and turns the
answer into a response. Nothing here imports a web framework, reads a header or sets a cookie (TLS and the cookie stay
in the Nuxt server).

    rules = Rules.from_state(settings, state, home, hostname=..., lan_ip=...)
    verdict = admit(Request(ip, host, session, origin, write), rules)    # Allowed | Refused
    session = Session(rules, state)                                       # the login's signed cookie, its tries
    session.login("director", password, ip, now)                          # ("ok"|"failed"|"locked"|"wait", seconds)

The order is the v1's: a write that carries an Origin (a browser: the console's server never sends one) is `csrf`; a Host
that is not one of the console's names (DNS rebinding) is `host`; a client off loopback and LAN_NET (or a device of
REMOTE_DEVICES) is remote and must be an authorised device (`unknown`) while the Director has not cut the access with
operating/REMOTE_HOLD (`closed`); then the login: `ok` (exempt, or a valid session) or `required`. Admission itself writes
nothing: the audit and the use count of remote devices belong to whoever runs the console.
"""
from __future__ import annotations

import hashlib
import hmac
import ipaddress
import json
import math
import re
import threading
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Optional, Union

SESSION_H = 6          # hours: CONSOLE_SESSION_H's default
LOGIN_FAILS = 5        # failed logins per address…
LOGIN_WINDOW_S = 900   # …within these seconds (sliding) lock it
PBKDF2_ROUNDS = 300_000

HOLD_FILE = "operating/REMOTE_HOLD"
DEVICES_FILE = "operating/remote-devices.json"
AUTH_FILE = "runtime/console.auth"

REFUSALS = {
    "host": "Nom d'hôte non admis par la console : l'ajouter à CONSOLE_HOSTS, puis redémarrer la console.",
    "csrf": "Requête de navigateur refusée : cette console ne parle qu'à son serveur (sans Origin).",
    "closed": "Accès distant coupé : REMOTE ON sur Discord, ou « Rouvrir » depuis la console sur le LAN, le rouvre.",
    "unknown": "Appareil non autorisé ({ip}) : à autoriser depuis la console du desktop, Réglages › Accès distant.",
}


@dataclass(frozen=True)
class Request:
    """What admission needs of a request: the peer address, the Host header, the session cookie's value, the Origin header
    (None when absent) and whether it writes."""
    ip: str
    host: Optional[str] = None
    session: Optional[str] = None
    origin: Optional[str] = None
    write: bool = False


@dataclass(frozen=True)
class Allowed:
    """`remote`: the client is off the LAN; `device`: the authorised device's name ("" for a local client); `login`: `ok`
    (exempt or a valid session) or `required`."""
    remote: bool
    login: str
    device: str = ""


@dataclass(frozen=True)
class Refused:
    """`code`: the HTTP status; `reason`: host | csrf | unknown | closed; `message`: what the client is told."""
    code: int
    reason: str
    message: str


@dataclass(frozen=True)
class Rules:
    """The standing rules, from the configuration; the files that change at run time (the devices, the cut) are read at each
    question through `file_devices` and `cut`. `names` and `ports` are the Host values the console answers (lowercase, no
    port; `ports` the console's own); `lan` LAN_NET; `conf_devices` REMOTE_DEVICES {ip: name}, remote even inside the LAN;
    `loopback_exempt` no login for loopback (the console listens on 127.0.0.1 only); `session_s` the session's length."""
    names: frozenset
    ports: frozenset
    lan: Optional[Union[ipaddress.IPv4Network, ipaddress.IPv6Network]] = None
    conf_devices: dict = field(default_factory=dict)
    loopback_exempt: bool = False
    session_s: int = SESSION_H * 3600
    file_devices: Callable[[], dict] = field(default=dict, compare=False)
    cut: Callable[[], bool] = field(default=lambda: False, compare=False)

    @classmethod
    def from_state(cls, settings, state, home: "Path | str", *, hostname: str = "", lan_ip: str = "",
                   ports: str = "", loopback_exempt: bool = False) -> "Rules":
        """`settings` a Settings, `state` a StateStore, `home` the folder holding operating/ (REMOTE_HOLD is a file whose
        existence is the cut); `hostname` and `lan_ip` this machine's (the caller looks them up); `ports` the console's own
        (space or comma separated, default CONSOLE2_PORT); `loopback_exempt` see the class."""
        get = settings.get
        stack_host = get("STACK_HOST")
        bind = get("CONSOLE_BIND") or get("STACK_BIND") or "127.0.0.1"
        lan_host = stack_host or ("localhost" if bind == "127.0.0.1" else lan_ip or "localhost")
        names = {"localhost", "127.0.0.1", "[::1]", hostname, f"{hostname}.local" if hostname else "", lan_host, lan_ip,
                 stack_host, *re.split(r"[\s,]+", get("CONSOLE_HOSTS"))}
        lan = _network(get("LAN_NET"))
        conf = _conf_devices(get("REMOTE_DEVICES"))
        session_s = _session_hours(get("CONSOLE_SESSION_H")) * 3600
        hold = Path(home) / HOLD_FILE
        rules = cls(names=frozenset(n.lower() for n in names if n),
                    ports=frozenset(p for p in re.split(r"[\s,]+", ports or get("CONSOLE2_PORT") or "3150") if p.isdigit()),
                    lan=lan, conf_devices=conf, loopback_exempt=loopback_exempt, session_s=session_s,
                    file_devices=lambda: _file_devices(state, lan), cut=hold.exists)
        return rules

    def client(self, ip: str) -> "tuple[str, bool]":
        """(address, remote?) from the peer address: remote = neither loopback nor in LAN_NET; a device of REMOTE_DEVICES is
        remote even inside the LAN; an address that is not one is remote."""
        try:
            a = ipaddress.ip_address(ip)
        except ValueError:
            return ip, True
        if a.version == 6 and a.ipv4_mapped:
            a = a.ipv4_mapped
        s = str(a)
        return s, s in self.conf_devices or not (a.is_loopback or (self.lan is not None and a.version == self.lan.version and a in self.lan))

    def devices(self) -> dict:
        """The authorised remote devices {ip: name}: REMOTE_DEVICES (its name wins) and the ones authorised from the console."""
        return {**self.file_devices(), **self.conf_devices}

    def refusal(self, ip: str) -> Optional["Refused"]:
        """Why this address may not go on, the device rule alone (no host, no login): `unknown` for a remote client that is
        not an authorised device, `closed` while the access is cut; None for a local client or an admitted device. What a
        live stream asks again and again to know whether it must end."""
        addr, remote = self.client(ip)
        if not remote:
            return None
        why = "unknown" if addr not in self.devices() else "closed" if self.cut() else ""
        return Refused(403, why, REFUSALS[why].format(ip=addr)) if why else None

    def host_ok(self, host: Optional[str]) -> bool:
        name, _, port = (host or "").strip().lower().rpartition(":")
        return bool(name) and name in self.names and port in self.ports

    def exempt(self, ip: str) -> bool:
        """No login: a loopback client when the console listens on loopback only."""
        if not self.loopback_exempt:
            return False
        try:
            a = ipaddress.ip_address((ip or "").strip())
        except ValueError:
            return False
        if a.version == 6 and a.ipv4_mapped:
            a = a.ipv4_mapped
        return a.is_loopback


def admit(req: Request, rules: Rules, session: Optional["Session"] = None) -> Union[Allowed, Refused]:
    """The verdict on a request. `session` validates its cookie for the login level (none: a login is always `required`)."""
    if req.write and req.origin:
        return Refused(403, "csrf", REFUSALS["csrf"])
    if not rules.host_ok(req.host):
        return Refused(403, "host", REFUSALS["host"])
    if (refused := rules.refusal(req.ip)) is not None:
        return refused
    addr, remote = rules.client(req.ip)
    device = rules.devices().get(addr, "") if remote else ""
    ok = rules.exempt(req.ip) or (session is not None and session.valid(req.session))
    return Allowed(remote, "ok" if ok else "required", device)


def _session_hours(raw) -> int:
    """CONSOLE_SESSION_H: a whole number of hours >= 1; anything else, SESSION_H."""
    s = raw.strip() if isinstance(raw, str) else ""
    return int(s) if re.fullmatch(r"[0-9]+", s) and int(s) >= 1 else SESSION_H


def _login_wait(tries, now: float, fails: int = LOGIN_FAILS, window: int = LOGIN_WINDOW_S) -> int:
    """The seconds an address waits before its next try: `fails` failed tries within the last `window` s lock it until the
    oldest of them leaves the window (0: it may try)."""
    live = sorted(t for t in tries if now - window < t <= now)
    if len(live) < fails:
        return 0
    return max(1, math.ceil(live[len(live) - fails] + window - now))


def login_refusal(wait: int) -> str:
    """What a locked address is told."""
    return (f"Trop d'essais ratés depuis cette adresse ({LOGIN_FAILS} en {LOGIN_WINDOW_S // 60} min) : "
            f"réessaie dans {-(-wait // 60)} min.")


def _pw_hash(password: str, salt: str) -> str:
    return hashlib.pbkdf2_hmac("sha256", password.encode(), bytes.fromhex(salt), PBKDF2_ROUNDS).hex()


class Session:
    """The login: `<user>.<expiry>.<hmac>` cookies signed with the secret `bin/console passwd` rotates (a new password logs
    every device out; nothing is stored server-side), and the failed tries per address, in memory (a restart forgets them).
    The credentials are runtime/console.auth {user, salt, hash, secret}, read at each use."""

    def __init__(self, rules: Rules, state, clock: Optional[Callable[[], float]] = None):
        import time
        self._rules, self._state, self._now = rules, state, clock or time.time
        self._tries: "dict[str, list[float]]" = {}
        self._lock, self._gate = threading.Lock(), threading.Lock()

    def credentials(self) -> Optional[dict]:
        """The login registered by `bin/console passwd`, None when there is none (or it is unreadable)."""
        try:
            a = json.loads(self._state.read(AUTH_FILE) or "")
        except ValueError:
            return None
        return a if isinstance(a, dict) and {"user", "salt", "hash", "secret"} <= set(a) else None

    def cookie(self) -> Optional[str]:
        """A new session cookie for the registered user, None without credentials; it expires `session_s` from now."""
        a = self.credentials()
        if a is None:
            return None
        exp = str(int(self._now()) + self._rules.session_s)
        user = a["user"]
        return f"{user}.{exp}.{self._sign(a, user, exp)}"

    def valid(self, value: Optional[str]) -> bool:
        """The signature, the user, the current secret, and an expiry in force at most `session_s` ahead (a cookie signed for
        longer, as every one before CONSOLE_SESSION_H, is refused whatever its signature)."""
        a = self.credentials()
        user, _, rest = (value or "").partition(".")
        exp, _, sig = rest.partition(".")
        now = self._now()
        if not (a and user == a["user"] and exp.isascii() and exp.isdigit() and now < int(exp) <= now + self._rules.session_s):
            return False
        return hmac.compare_digest(sig, self._sign(a, user, exp))

    @staticmethod
    def _sign(a: dict, user: str, exp: str) -> str:
        return hmac.new(bytes.fromhex(a["secret"]), f"{user}.{exp}".encode(), "sha256").hexdigest()

    def login(self, user: str, password: str, ip: str) -> "tuple[str, int]":
        """("ok", 0), ("failed", 0), ("locked", wait) when this failure is the LOGIN_FAILS-th of the window (the address now
        waits), ("wait", s) when the address was locked already (refused with no hash). One login is verified at a time and
        the try is counted before the hash, so parallel requests from one address get no more tries; a success clears them.
        ("failed", 0) with no registered login at all."""
        a = self.credentials()
        if a is None:
            return "failed", 0
        with self._gate:
            now = self._now()
            wait = self._wait(ip, now)
            if wait:
                return "wait", wait
            with self._lock:
                self._tries.setdefault(ip, []).append(now)
            if hmac.compare_digest(user.encode(), a["user"].encode()) and hmac.compare_digest(_pw_hash(password, a["salt"]), a["hash"]):
                with self._lock:
                    self._tries.pop(ip, None)
                return "ok", 0
            wait = self._wait(ip, now)
        return ("locked", wait) if wait else ("failed", 0)

    def _wait(self, ip: str, now: float) -> int:
        with self._lock:
            live = [t for t in self._tries.get(ip, ()) if now - LOGIN_WINDOW_S < t <= now]
            for k in [k for k, ts in self._tries.items() if k != ip and max(ts) <= now - LOGIN_WINDOW_S]:
                del self._tries[k]   # the addresses done trying: the table stays as small as the ones trying
            if live:
                self._tries[ip] = live
            else:
                self._tries.pop(ip, None)
        return _login_wait(live, now)


def _network(raw: str):
    try:
        return ipaddress.ip_network(raw, strict=False) if raw else None
    except ValueError:
        return None   # not a network: every client off loopback is remote


def _conf_devices(raw: str) -> dict:
    """REMOTE_DEVICES "name=ip …" → {ip: name}; a malformed item is skipped."""
    out = {}
    for item in raw.split():
        name, _, ip = item.partition("=")
        try:
            if not name:
                raise ValueError
            out[str(ipaddress.ip_address(ip))] = name
        except ValueError:
            continue
    return out


def _device_ip(ip, lan) -> str:
    """The canonical form of an address a device may be authorised for: one unicast address, neither loopback nor in LAN_NET
    (a local address is never remote); else ValueError."""
    a = ipaddress.ip_address(ip.strip() if isinstance(ip, str) else "")
    if a.version == 6 and a.ipv4_mapped:
        a = a.ipv4_mapped
    if a.is_unspecified or a.is_multicast or a.is_reserved or a == ipaddress.ip_address("255.255.255.255"):
        raise ValueError(str(a))
    if a.is_loopback or (lan is not None and a.version == lan.version and a in lan):
        raise ValueError(str(a))
    return str(a)


def _device_name(name) -> str:
    n = re.sub(r"\s+", " ", name).strip() if isinstance(name, str) else ""
    if not n or len(n) > 40 or not n.isprintable():
        raise ValueError(n)
    return n


def _file_devices(state, lan) -> dict:
    """operating/remote-devices.json {ip: name}. Missing, unreadable or not an object: no device (closed, never open); an
    entry that is not a valid device is skipped."""
    raw = state.read(DEVICES_FILE)
    out = {}
    for ip, name in (raw.items() if isinstance(raw, dict) else ()):
        try:
            out[_device_ip(ip, lan)] = _device_name(name)
        except ValueError:
            continue
    return out
