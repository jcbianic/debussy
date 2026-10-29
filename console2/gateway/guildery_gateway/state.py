"""Le Snapshot : les cartes de improvements() (bin/console), étapes, contextes, agents. Lecture seule, jamais simulé :
ce que Guildery ne dit pas est absent (champ optionnel) ou nommé dans `unavailable`.

Correspondance étape/stage et champs : console2/MAPPING.md §§ 2-3.
"""
from __future__ import annotations

import hashlib
import json
import re
import threading
import time
from datetime import datetime, timezone

from . import v1
from .models import (
    FUTURE_FEATURES, AgentsView, BlockedView, CardView, Context, FramingView, Snapshot, StepView, Versions,
)

SELF = "self"
# Les ids sont ceux que la console Nuxt connaît (app/utils/boardModel.ts DEFAULT_STACKS, cards.ts) : le stage v1 s'y range.
STEPS = [
    StepView(id="framing", label="Cadrage"),
    StepView(id="awaiting-verdict", label="Attente du verdict", waitCause="verdict"),
    StepView(id="building", label="Construction"),
    StepView(id="delivered", label="Livrée"),
    StepView(id="closed", label="Fermée"),
]
STEP_OF_STAGE = {"dropped": "framing", "framed": "awaiting-verdict", "building": "building", "landed": "delivered", "closed": "closed"}
# Ce que cette passerelle sert (le reste de FUTURE_FEATURES est `unavailable`). A4 y ajoute ce qu'il sert.
PRODUCED: set[str] = {"themes", "host"}
CAPABILITIES: list[str] = ["verdict"]   # J3 : le seul verdict (commands.py) ; tout autre kind répond « unsupported »
BLOCKED_RUNS = {"failed": "échouée", "lost": "perdue", "stopped": "arrêtée"}


def utc(s) -> str | None:
    """Un instant v1 (ISO avec ou sans fuseau ; sans, heure de Paris) en ISO UTC « Z »."""
    d = v1.load().parse_ts(s) if s else None
    return d.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z") if d else None


def _text(x) -> str:
    if isinstance(x, (list, tuple)):
        return "\n".join(str(i) for i in x)
    return "" if x is None else str(x)


def _since(c: dict) -> str:
    run, reply = c.get("run"), c.get("reply") or {}
    if c["stage"] in ("landed", "closed"):
        t = c.get("done_at")
    elif c["stage"] == "building":
        t = (run or {}).get("started_at") or reply.get("at")
    elif c["stage"] == "framed":
        t = c.get("framed_at")
    else:
        t = c.get("dropped_at")
    return utc(t or c.get("since")) or utc(c.get("since")) or ""


def _framing(c: dict, reframes: int, themes: dict[str, str]) -> FramingView | None:
    if not c.get("framed_at"):   # idée pas encore cadrée : pas de cadrage
        return None
    reply = c.get("reply") or {}
    ans = reply.get("answer")
    if c["stage"] in ("building", "landed"):
        status = "validated"
    elif c["stage"] == "closed":
        status = "rejected" if ans == "close" else "awaiting-verdict"
    elif ans == "reframe" and (v1.load().parse_ts(reply.get("at")) or 0) >= (v1.load().parse_ts(c["framed_at"]) or 0):
        status = "adjusting"
    else:
        status = "awaiting-verdict"
    fields = {
        "trigger": c.get("idea"), "problem": c.get("problem"), "evidence": c.get("evidence"), "change": c.get("change"),
        "expectedEffect": c.get("expected_effect"), "risk": c.get("risk"), "size": c.get("size"), "files": c.get("files"),
        "kind": c.get("kind"), "scope": c.get("scope"), "theme": themes.get(c.get("theme") or ""),
    }
    fields = {k: t for k, v in fields.items() if (t := _text(v).strip())}
    m = re.search(r"\n\nNote : (.*)\Z", reply.get("note") or "", re.S)
    note = m[1].strip() if m and reply.get("answer") in ("reframe", "later", "close") else None
    return FramingView(version=1 + reframes, status=status, fields=fields, note=note or None)


def card_view(c: dict, reframes: int, themes: dict[str, str]) -> CardView:
    run, reply = c.get("run"), c.get("reply") or {}
    out = dict(
        context=SELF, task=c["id"], step=STEP_OF_STAGE[c["stage"]], since=_since(c), title=c["title"],
        description=(c.get("problem") or c.get("idea") or None),
        framing=_framing(c, reframes, themes), theme=themes.get(c.get("theme") or "") or None,
    )
    if run:
        out["session"] = run["id"]
        if run["status"] == "running":
            out["where"] = "local"
    if c["stage"] == "landed" and c.get("done_at"):
        go = reply.get("at") if reply.get("answer") == "go" else None
        t0, t1 = v1.load().parse_ts(go or (run or {}).get("started_at")), v1.load().parse_ts(c["done_at"])
        if t0 and t1 and t1 >= t0:
            out["deliveryMs"] = int((t1 - t0).total_seconds() * 1000)
    if c["stage"] == "building" and run and run["status"] in BLOCKED_RUNS:
        out["blocked"] = BlockedView(kind="delivery", reason=f"application {BLOCKED_RUNS[run['status']]} : le maestro reprend",
                                     at=utc(run.get("ended_at") or run.get("started_at")) or "")
    # rev : l'empreinte du contenu de la carte (jamais l'horloge : `age_h` en est exclu).
    stable = {k: v for k, v in c.items() if k != "age_h"}
    out["rev"] = hashlib.sha1(json.dumps(stable, sort_keys=True, default=str).encode()).hexdigest()[:16]
    return CardView(**out)


def agents_view() -> AgentsView:
    """PAUSE (le kill-switch de Guildery : aucune session ne démarre) est l'interrupteur des agents."""
    p = v1.load().PAUSE
    try:
        return AgentsView(state="suspended", since=utc(datetime.fromtimestamp(p.stat().st_mtime, timezone.utc).isoformat()))
    except OSError:
        return AgentsView(state="active")


class Source:
    """Le snapshot courant. Recalculé au plus toutes les `ttl` secondes ; `rev` : parti de l'horloge au démarrage
    (comme Debussy, pour qu'un redémarrage ne repasse jamais sous la rev vue), puis +1 exactement quand le contenu change."""

    def __init__(self, ttl: float = 2.0):
        self.ttl, self._lock = ttl, threading.Lock()
        self._rev, self._digest, self._at, self._snap = int(time.time() * 1000), None, 0.0, None
        self.running = 0

    def compute(self) -> Snapshot:
        m = v1.load()
        msgs, sess = m.messages(), m.sessions()
        cards = m.improvements(msgs, sess)
        themes = {t["id"]: t["label"] for t in m.read_themes()[0]}
        reframes: dict[str, int] = {}
        for x in msgs:
            if x["who"] == "director" and x["proposal"] and x["answer"] == "reframe":
                reframes[x["proposal"]] = reframes.get(x["proposal"], 0) + 1
        self.running = sum(1 for s in sess if s["status"] == "running")
        body = dict(
            contexts=[Context(id=SELF, label="Self")], steps=STEPS,
            cards=[card_view(c, reframes.get(c["id"], 0), themes) for c in cards],
            versions=Versions(), incidents=[], capabilities=list(CAPABILITIES),
            unavailable=[f for f in FUTURE_FEATURES if f not in PRODUCED], features=[],
            agents=agents_view(), sessionsRunning=self.running,
        )
        digest = hashlib.sha1(json.dumps(Snapshot(rev=0, at="", **body).dump(), sort_keys=True).encode()).hexdigest()
        if digest != self._digest:
            self._digest, self._rev = digest, self._rev + (1 if self._digest is not None else 0)
        return Snapshot(rev=self._rev, at=datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"), **body)

    def current(self) -> Snapshot:
        with self._lock:
            if self._snap is None or time.monotonic() - self._at >= self.ttl:
                self._snap, self._at = self.compute(), time.monotonic()
            return self._snap


    def fresh(self) -> Snapshot:
        """Le snapshot recalculé maintenant (après une écriture : le reçu porte la rev qui la contient)."""
        with self._lock:
            self._snap, self._at = self.compute(), time.monotonic()
            return self._snap


SOURCE = Source()
