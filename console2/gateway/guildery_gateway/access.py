"""La décision d'accès de la console v2 (MAPPING.md § 17) : la console Nuxt demande, pour CHAQUE requête qu'elle reçoit (pages, /api/*,
flux), si ce client peut lire. Les règles sont celles de `guildery.api.access` (garde anti DNS-rebinding, loopback ou LAN_NET = local, appareil
autorisé hors coupure operating/REMOTE_HOLD, login) ; ce module n'en traduit que le verdict. Seule la console, depuis cette machine, peut poser
la question (GET /api/access) : la passerelle n'écoute que 127.0.0.1.

Clients DISTANTS : la comptabilité de l'accès est `Audit` (ci-dessous, l'ancien `Remote` de la v1) : le journal `remote.refused` (par `Ledger.record`),
l'usage de l'appareil et le panneau « Accès distant » (`runtime/remote.json`, par `StateStore`). Elle est appelée pour chaque client distant jugé et
vidée par loops.py (`flush`). Clients LAN et loopback : jamais d'écriture.
"""
from __future__ import annotations

import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable

from guildery.api.access import HOLD_FILE, Refused, Request, Rules, admit
from guildery.repository.state_store import PARIS, StateStore
from guildery.service.ledger import Ledger

from . import auth, conf
from .paths import state_home

STATE = "runtime/remote.json"   # le panneau : {last, refused, recent, hold}, relu au démarrage et à la prise de main
EVENT_EVERY_S = 60              # les refus d'une adresse, pour une raison, font un événement par minute (avec leur nombre)
RECENT = 20


def _iso(ts: float) -> str:
    return datetime.fromtimestamp(ts, timezone.utc).astimezone(PARIS).isoformat(timespec="seconds")


class Audit:
    """Le compte de l'accès distant (nom, usage, refus), tenu par la passerelle : les verdicts sont ceux de `guildery.api.access` (`rules`), le journal est
    `ledger`, le fichier du panneau `store`. `admit` note, `flush` (le tour de loops.py) journalise ce qui est dû et écrit le fichier s'il a changé.
    Les événements : remote.refused (un par adresse et raison et par minute, avec `count`), remote.cut / remote.reopen quand la coupure change hors
    de la console (`REMOTE OFF` / `REMOTE ON` sur Discord : bin/responder pose et lève REMOTE_HOLD)."""

    def __init__(self, store: StateStore, ledger: Ledger, rules: Callable[[], Rules], home: Path | str, clock: Callable[[], float] = time.time):
        self._store, self._ledger, self._rules, self._home, self._clock = store, ledger, rules, Path(home), clock
        self._lock = threading.Lock()
        s = store.read(STATE)
        s = s if isinstance(s, dict) else {}
        self.last: dict = s.get("last") or {}         # nom de l'appareil -> sa dernière requête distante (epoch)
        self.refused: dict = s.get("refused") or {}   # adresse inconnue -> {count, last}
        self.recent: list = s.get("recent") or []     # les 20 derniers refus : {at, ip, device, reason}
        self.hold = s.get("hold")                     # la coupure vue en dernier, {at: mtime de REMOTE_HOLD, by, src?} ; None : ouvert
        self.pending: dict = {}                       # (ip, raison) -> [refus pas encore dans un événement, heure du dernier événement]
        self.dirty = False

    def admit(self, ip: str) -> str:
        """"" quand la requête peut continuer (une requête distante compte comme usage de l'appareil) ; sinon pourquoi elle est refusée :
        `unknown` (pas un appareil autorisé) ou `closed` (coupé). Un client local : "", rien n'est noté."""
        rules = self._rules()
        addr, remote = rules.client(ip)
        if not remote:
            return ""
        device, now = rules.devices().get(addr, ""), self._clock()
        refusal = rules.refusal(ip)
        with self._lock:
            self.dirty = True
            if refusal is None:
                self.last[device] = now
                return ""
            reason = refusal.reason
            at = _iso(now)
            self.recent = (self.recent + [{"at": at, "ip": addr, "device": device, "reason": reason}])[-RECENT:]
            if not device:
                r = self.refused.setdefault(addr, {"count": 0, "last": ""})
                r["count"], r["last"] = r["count"] + 1, at
            p = self.pending.setdefault((addr, reason), [0, 0.0])
            p[0] += 1
            if now - p[1] >= EVENT_EVERY_S:
                self._event(addr, reason, p, now)
            return reason

    def flush(self) -> None:
        """Le tour de la boucle : une coupure ou une réouverture faite sur Discord journalisée, les événements de refus dus, `runtime/remote.json` écrit s'il a changé."""
        now = self._clock()
        with self._lock:
            self._sync_hold()
            for (ip, reason), p in self.pending.items():
                if p[0] and now - p[1] >= EVENT_EVERY_S:
                    self._event(ip, reason, p, now)
            self.pending = {k: p for k, p in self.pending.items() if p[0] or now - p[1] < EVENT_EVERY_S}
            self._save()

    def reload(self) -> None:
        """À la prise de main : la v1 a pu écrire `runtime/remote.json` depuis le démarrage. On relit le fichier DANS cet objet ; l'usage compté ici pendant ce temps est gardé."""
        s = self._store.read(STATE)
        s = s if isinstance(s, dict) else {}
        with self._lock:
            mine = dict(self.last)
            theirs = s.get("last") or {}
            self.refused, self.recent, self.hold = s.get("refused") or {}, s.get("recent") or [], s.get("hold")
            self.last = {n: max(theirs.get(n, 0), mine.get(n, 0)) for n in {*theirs, *mine}}
            self.dirty = True   # le fusionné est réécrit au premier tour

    # -- dedans
    def _event(self, ip: str, reason: str, p: list, now: float) -> None:
        self._ledger.record("remote.refused", ip=ip, device=self._rules().devices().get(ip, ""), reason=reason, count=p[0])
        p[0], p[1] = 0, now

    def _hold_mtime(self) -> float | None:
        try:
            return (self._home / HOLD_FILE).stat().st_mtime
        except OSError:
            return None

    def _sync_hold(self) -> None:
        """La coupure (REMOTE_HOLD) vue de l'extérieur : un `REMOTE OFF` (ou son renouvellement) ou un `REMOTE ON` de Discord, journalisé une fois (verrou tenu)."""
        m = self._hold_mtime()
        if m and (not self.hold or self.hold.get("at") != m):
            self._ledger.record("remote.cut", by="discord", renewed=bool(self.hold),
                                text=self._store.read(HOLD_FILE).strip()[:200])
            self.hold, self.dirty = {"at": m, "by": "discord"}, True
        elif not m and self.hold:
            self._ledger.record("remote.reopen", by="discord", cut=_iso(self.hold["at"]))
            self.hold, self.dirty = None, True

    def _save(self) -> None:
        if not self.dirty:
            return
        self.dirty = False
        self._store.write(STATE, {"last": self.last, "refused": self.refused, "recent": self.recent, "hold": self.hold}, indent=None)


_audit: Audit | None = None
_lock = threading.Lock()


def audit() -> Audit:
    """L'Audit de la passerelle, construit au premier besoin sur l'état lu (un seul objet, un seul verrou, pour `decide` et pour loops.py)."""
    global _audit
    with _lock:
        if _audit is None:
            home = state_home()
            store = StateStore(home)
            _audit = Audit(store, Ledger(store, conf.settings(), home=home), auth.rules, home)
        return _audit


def reset() -> None:
    """Oublie l'Audit (les tests : un état neuf)."""
    global _audit
    with _lock:
        _audit = None


def host_ok(host: str | None) -> bool:
    return auth.rules().host_ok(host)


def decide(ip: str, host: str | None, session: str | None = None) -> dict:
    """{allow: True, remote, login} ou {allow: False, status, reason, message} ; `reason` : host | unknown | closed (coupure). L'ordre est celui de la
    v1 : nom d'hôte, appareil (hors coupure), puis login : `login` vaut `ok` (client exempté ou cookie de session valide) ou `required`."""
    verdict = admit(Request(ip, host, session), auth.rules(), auth.session())
    if isinstance(verdict, Refused):
        if verdict.reason in ("unknown", "closed"):
            audit().admit(ip)   # distant refusé : journalise le refus
        return {"allow": False, "status": verdict.code, "reason": verdict.reason, "message": verdict.message}
    if verdict.remote:
        audit().admit(ip)   # distant admis : compte l'usage de l'appareil
    return {"allow": True, "remote": verdict.remote, "login": verdict.login}
