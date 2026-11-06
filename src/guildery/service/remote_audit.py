"""remote_audit: the accounting of the remote console's access: which device used it, who was refused, what the Director cut (Discord or console).

    audit = RemoteAudit(store, ledger, judge, home)     # `judge()`: the access rules now (api.access.Rules): client, devices, refusal
    audit.admit(ip)      # "" when the request goes on (a remote one counts as the device's use), else why it is refused; a local client: nothing noted
    audit.flush()        # the loop's turn: the cut or reopening done on Discord, the refusal events that are due, runtime/remote.json if it changed
    audit.reload()       # at the takeover from the v1: its file is read back into this object

The verdicts are the judge's, never decided here. The state of the panel (`last`, `refused`, `recent`, `hold`) is read at the start and
written by `flush` only when it changed; the events (`remote.refused`, `remote.cut`, `remote.reopen`) go to the ledger. Local clients
(loopback, LAN): never a write. Moved from the gateway (access.py, the v1's `Remote` before it): the gateway keeps the HTTP verdict.
"""
from __future__ import annotations

import threading
import time
from pathlib import Path
from typing import Callable, Optional, Protocol

from guildery.domain import limits
from guildery.domain.moment import paris_epoch
from guildery.repository.state_store import StateStore
from guildery.service.ledger import Ledger

__all__ = ["RemoteAudit", "Judge", "STATE"]

STATE = "runtime/remote.json"   # the panel: {last, refused, recent, hold}, read at the start and at the takeover
HOLD = limits.FLAG_FILES["REMOTE_HOLD"]   # operating/REMOTE_HOLD: the remote access cut (bin/responder sets and lifts it)
EVENT_EVERY_S = 60              # the refusals of an address, for one reason, make one event a minute (with their count)
RECENT = 20


class Refusal(Protocol):
    reason: str


class Judge(Protocol):
    """What the audit asks of the access rules (api.access.Rules answers it): a service never imports the `api` tier."""

    def client(self, ip: str) -> "tuple[str, bool]": ...
    def devices(self) -> dict: ...
    def refusal(self, ip: str) -> Optional[Refusal]: ...


class RemoteAudit:
    """Le compte de l'accès distant (nom, usage, refus), tenu par la passerelle : les verdicts sont ceux du juge d'accès (`judge`, `guildery.api.access.Rules` côté passerelle), le journal est
    `ledger`, le fichier du panneau `store`. `admit` note, `flush` (le tour de loops.py) journalise ce qui est dû et écrit le fichier s'il a changé.
    Les événements : remote.refused (un par adresse et raison et par minute, avec `count`), remote.cut / remote.reopen quand la coupure change
    (`REMOTE OFF` / `REMOTE ON` sur Discord : bin/responder pose et lève REMOTE_HOLD ; ou l'interrupteur de la console)."""

    def __init__(self, store: StateStore, ledger: Ledger, judge: Callable[[], Judge], home: Path | str, clock: Callable[[], float] = time.time):
        self._store, self._ledger, self._judge, self._home, self._clock = store, ledger, judge, Path(home), clock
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
        rules = self._judge()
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
            at = paris_epoch(now)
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
        self._ledger.record("remote.refused", ip=ip, device=self._judge().devices().get(ip, ""), reason=reason, count=p[0])
        p[0], p[1] = 0, now

    def _hold_mtime(self) -> float | None:
        try:
            return (self._home / HOLD).stat().st_mtime
        except OSError:
            return None

    def _sync_hold(self) -> None:
        """La coupure (REMOTE_HOLD) : un `REMOTE OFF` (ou son renouvellement) de Discord, ou la coupure de la console (son texte dit « via console »), ou un `REMOTE ON`, journalisé une fois (verrou tenu)."""
        m = self._hold_mtime()
        if m and (not self.hold or self.hold.get("at") != m):
            text = self._store.read(HOLD).strip()[:200]
            by = "console" if "via console" in text.lower() else "discord"
            self._ledger.record("remote.cut", by=by, renewed=bool(self.hold), text=text)
            self.hold, self.dirty = {"at": m, "by": by}, True
        elif not m and self.hold:
            self._ledger.record("remote.reopen", by="discord", cut=paris_epoch(self.hold["at"]))
            self.hold, self.dirty = None, True

    def _save(self) -> None:
        if not self.dirty:
            return
        self.dirty = False
        self._store.write(STATE, {"last": self.last, "refused": self.refused, "recent": self.recent, "hold": self.hold}, indent=None)
