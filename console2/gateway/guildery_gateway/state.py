"""Le Snapshot : les cartes de improvements() (bin/console), étapes, contextes, agents. Lecture seule, jamais simulé :
ce que Guildery ne dit pas est absent (champ optionnel) ou nommé dans `unavailable`.

Correspondance étape/stage et champs : console2/MAPPING.md §§ 2-3.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import threading
import time
from datetime import datetime, timezone
from pathlib import Path

from . import commands, journal, landing, production
from . import thread as thread_mod
from . import quota as quota_mod
from . import stats as stats_mod
from . import releases as rel_mod
from . import sessions as sess_mod
from . import exchanges as exchanges_mod
from . import supervision as supervision_mod
from . import flow
from . import pool as pool_mod
from . import mail as mail_mod
from . import sidebar as sidebar_mod
from . import voice as voice_mod
from guildery.domain import card_time
from guildery.service import land
from .clock import iso, now_iso, parse, utc
from .paths import state_home
from .models import (
    FUTURE_FEATURES, AgentsView, BlockedView, BoardWhereView, BrandView, CardTotalView, CardView, Context, FramingView, LandingView, OrchestratedView, ScopeWaitView, Snapshot, Versions,
    WaitingDirectorView,
)
from .steps import STEPS, adjusting, entered_at, pr_of, step_of

SELF = "self"
HELD_WHY = "Go en réserve : Mode présence"   # la raison d'une carte dont le Go attend l'extinction du Mode présence (écart local n° 17)
UNSORTED = "À classer"   # le mot de la v1 pour une carte sans thème ; sans lui, la console devine un sujet d'après le titre
# Ce que cette passerelle sert (le reste de FUTURE_FEATURES est `unavailable`). A4 y ajoute ce qu'il sert.
PRODUCED: set[str] = {"themes", "host", "sessions", "card-diff", "card-comments", "card-thread", "card-metrics", "card-visual", "card-proto", "card-deliverables", "card-exchanges", "card-postmortem", "card-usage", "card-questions", "consumption", "settings-read"}
CAPABILITIES: list[str] = list(commands.SERVED)   # ce que commands.py sert (verdict, close, problem, later, comment, retry, answer) ; tout autre kind répond « unsupported »
BRAND_ICON = "/api/brand/icon"   # servi par app.py : le logo de la v1


def board_where() -> BoardWhereView:
    """Le mode d'exécution du board Auto-amélioration (ProposalFlow.modes, operating/workers.json) : réglé dans l'en-tête du board,
    il dit où part un Go (MAPPING.md § 10)."""
    m = flow.get().modes.get(SELF)
    return BoardWhereView(mode=m.mode, default=m.default)


def board_cards() -> str:
    """Le mode des nouvelles cartes du board Auto-amélioration (`card_mode` de operating/workers.json) : classic ou orchestrated."""
    return flow.get().modes.get(SELF).cards
DEFAULT_ICON = "/debussy.svg"    # servi par la console : l'icône de Debussy
PNG = b"\x89PNG\r\n\x1a\n"


def _text(x) -> str:
    if isinstance(x, (list, tuple)):
        return "\n".join(str(i) for i in x)
    return "" if x is None else str(x)


def _framing(c: dict, reframes: int, themes: dict[str, str], msgs: list[dict] | None = None) -> FramingView | None:
    if not c.get("framed_at"):   # idée pas encore cadrée : pas de cadrage
        return None
    reply = c.get("reply") or {}
    ans = reply.get("answer")
    # Une réponse à une question ou un Ajuster plus récents que le cadrage : AIOps recadre (steps.adjusting), la carte est en « Cadrage »
    # (proposition 2026-11-04-d12). L'ajustement d'une réponse est le sien : la note d'un Ajuster déjà recadré n'est plus la sienne.
    adj = adjusting(c, msgs)
    by_answer = bool(adj) and adj[0] == "answer"
    if c["stage"] == "building" and ans == "refuse":
        status = "adjusting"   # refused at « À valider »: his note went back to the card's session, which redeposits its before/after
    elif c["stage"] in ("building", "validate", "landed"):
        status = "validated"
    elif c["stage"] == "closed":
        status = "rejected" if ans == "close" else "awaiting-verdict"
    elif adj:
        status = "adjusting"
    else:
        status = "awaiting-verdict"
    fields = {
        "trigger": c.get("idea"), "problem": c.get("problem"), "evidence": c.get("evidence"), "change": c.get("change"),
        "expectedEffect": c.get("expected_effect"), "risk": c.get("risk"), "size": c.get("size"),
        # Le périmètre d'une carte Guildery, ce sont les fichiers qu'elle change (`files`) ; son `scope` (instance, core, module:<id>) est une zone.
        "scope": c.get("files"), "area": c.get("scope"),
        "kind": c.get("kind"), "theme": themes.get(c.get("theme") or "") or UNSORTED,
    }
    fields = {k: t for k, v in fields.items() if (t := _text(v).strip())}
    m = re.search(r"\n\nNote : (.*)\Z", reply.get("note") or "", re.S)
    note = m[1].strip() if m and reply.get("answer") in ("reframe", "later", "close", "refuse") and not by_answer else None
    return FramingView(version=1 + reframes, status=status, fields=fields, note=note or None)


def card_view(c: dict, reframes: int, themes: dict[str, str], lands: dict[str, list[dict]] | None = None,
              threads: dict[str, list[dict]] | None = None, landing_marks: dict[str, dict] | None = None, pool: dict | None = None,
              waits: dict[str, WaitingDirectorView] | None = None, runs: dict[str, list[dict]] | None = None) -> CardView:
    run, reply = c.get("run"), c.get("reply") or {}
    msgs = (threads or {}).get(c["id"], [])
    out = dict(
        context=c.get("context") or SELF, task=c["id"], step=step_of(c, msgs), since=entered_at(c, msgs), title=c["title"],
        description=(c.get("problem") or c.get("idea") or None),
        framing=_framing(c, reframes, themes, msgs), theme=themes.get(c.get("theme") or "") or UNSORTED,
    )
    if run:
        out["session"] = run["id"]
        if run["status"] == "running":
            out["where"] = "local"
    if c["stage"] == "landed" and c.get("done_at"):
        go = reply.get("at") if reply.get("answer") == "go" else None
        t0, t1 = parse(go or (run or {}).get("started_at")), parse(c["done_at"])
        if t0 and t1 and t1 >= t0:
            out["deliveryMs"] = int((t1 - t0).total_seconds() * 1000)
    if (p := pr_of(c)):   # la PR de la carte (contexte de production) : lien, et « en attente de fusion » tant qu'elle est ouverte
        if p.url:
            out["publishPr"] = {"url": p.url}
        if p.step == "landing":
            out["awaitingMerge"] = True
    if (stop := landing.blocked_of(c, (lands or {}).get(f"improve-{c['id']}", []))):
        out["blocked"] = BlockedView(kind="delivery", reason=stop[0], at=stop[1])
    if (stall := c.get("framing_stall")):   # une idée qu'AIOps n'a pas reprise, sans session : « Relancer » la renvoie chez lui
        out["blocked"] = BlockedView(kind="framing", reason="aucune session ne la cadre : AIOps n'a pas répondu", at=utc(stall["since"]) or "")
    wait = pool_mod.wait_of(pool) if pool and pool["full"] else {}   # sans session et sans place : la cause est la taille du pool, pas un orchestrateur perdu
    if (go := c.get("go_stall")) and not out.get("blocked"):   # un Go qu'aucune session n'a repris (orchestre arrêté, refus) : « Relancer » le redit au maestro
        out["blocked"] = BlockedView(kind="delivery", at=utc(go["since"]) or "", **({"reason": "le Go est donné et aucune session n'y travaille"} | wait))
    if c.get("orch_step"):   # une carte orchestrée : son mode et sa phase (écart local n° 10), ce que dit déjà le moteur de son état
        held = c.get("orch_held") and out["step"] not in ("delivered", "closed", "rejected")   # Go en réserve (Mode présence, écart local n° 17) : en attente exprès, ni calée ni à relancer
        out["orchestrated"] = OrchestratedView(phase=c["orch_phase"] or None, why=HELD_WHY if held else c["why"], who="guildery" if held else c["who"], held=True if held else None,
                                               awaiting=True if c["orch_awaiting"] and out["step"] != "framing" else None, validating=True if c["orch_validating"] else None, agents=c.get("orch_agents"))
        if c["who"] == "governor" and not held and not out.get("blocked") and out["step"] not in ("delivered", "closed", "rejected"):   # calée : son orchestrateur ne tourne plus, « Relancer » le reprend
            out["blocked"] = BlockedView(kind="framing" if out["step"] == "framing" else "delivery", at=utc(c["since"]) or "", **({"reason": c["why"]} | wait))
    if (w := c.get("scope_wait")):   # le builder a écrit son périmètre et s'est arrêté (AWAITING-VERDICT) : la fiche le montre, la barre de verdict le tranche
        out["scopeWait"] = ScopeWaitView(session=w["session"], since=utc(w["at"]) or "", text=w["text"])
    out["total"] = _total(c, (runs or {}).get(c["id"], []))
    if (wait := (waits or {}).get(c["id"])):   # elle attend le Director (SUP-5) : le scan du superviseur, tel quel
        out["waitingDirector"] = wait
    if (mark := (landing_marks or {}).get(f"improve-{c['id']}")) and out["step"] not in ("delivered", "closed", "rejected"):
        out["landing"] = LandingView(phase=mark["phase"], since=utc(mark["since"]))   # bin/land en file ou en cours pour cette carte (runtime/landing/<slug>)
    # rev : l'empreinte du contenu de la carte (jamais l'horloge : `age_h` en est exclu).
    # Ce que le détail tire d'ailleurs (atterrissages, fil) y entre aussi : un nouvel événement relit la fiche.
    stable = {k: v for k, v in c.items() if k != "age_h"} | {
        "_land": [(e["ts"], e["kind"]) for e in (lands or {}).get(f"improve-{c['id']}", [])],
        "_landing": (landing_marks or {}).get(f"improve-{c['id']}"),
        "_journal": exchanges_mod.fingerprint(c["id"]),
        "_thread": thread_mod.fingerprint((threads or {}).get(c["id"], [])),
        "_wait": wait.dump() if wait else None,   # le retard qui bascule (la présence du Director) relit la fiche
        "_pr": (p.step, p.at, p.url) if (p := pr_of(c)) else None}
    out["rev"] = hashlib.sha1(json.dumps(stable, sort_keys=True, default=str).encode()).hexdigest()[:16]
    return CardView(**out)


def _total(c: dict, runs: list[dict]) -> CardTotalView | None:
    """Le temps et le coût cumulés de la carte (écart local n° 19) : du dépôt de l'idée (`since`) à son atterrissage ; le coût, c'est la somme des runs
    connus. Rien de l'horloge : le snapshot reste stable."""
    if not (since := utc(c.get("since"))):
        return None
    costs = [x for x in card_time._run_costs(sorted(runs, key=lambda r: r.get("started_at") or "")) if x is not None]   # records() est récent d'abord : une reprise se compte une fois, dans l'ordre
    return CardTotalView(since=since, until=utc(c.get("done_at")) if c["stage"] == "landed" else None, costUsd=sum(costs) if costs else None)


def _runs_by_card(sess: list[dict]) -> dict[str, list[dict]]:
    """{id de carte: ses enregistrements de session} en une passe : les runs `improve-<id>` et `card-<id>`, les sessions du fil `proposal-<id>`."""
    out: dict[str, list[dict]] = {}
    for s in sess:
        m = re.fullmatch(r"(?:improve|card)-(.+)", s.get("role") or "") or re.fullmatch(r"proposal-(.+)", sess_mod._TICK.sub("", s.get("thread") or ""))
        if m:
            out.setdefault(m[1], []).append(s)
    return out


def _themes() -> dict[str, str]:
    """{id: label} des thèmes bien formés de operating/improvement-themes.json (id texte, unique ; libellé non vide)."""
    try:
        d = json.loads((state_home() / "operating/improvement-themes.json").read_text())
    except (OSError, ValueError):
        return {}
    out: dict[str, str] = {}
    for t in d.get("themes") if isinstance(d, dict) and isinstance(d.get("themes"), list) else []:
        if isinstance(t, dict) and isinstance(t.get("id"), str) and t["id"] and t["id"] not in out \
                and isinstance(t.get("label"), str) and t["label"].strip():
            out[t["id"]] = t["label"].strip()
    return out


def agents_view() -> AgentsView:
    """PAUSE (le kill-switch de Guildery : aucune session ne démarre) est l'interrupteur des agents."""
    p = state_home() / "operating/PAUSE"
    try:
        return AgentsView(state="suspended", since=utc(datetime.fromtimestamp(p.stat().st_mtime, timezone.utc).isoformat()))
    except OSError:
        return AgentsView(state="active")


def logo() -> Path | None:
    """Le logo de l'instance : celui de CONSOLE_IMAGERY, sinon celui du moteur (bridge/console/logo.png, le seul fichier gardé de la v1),
    s'il se lit et est un PNG ; sinon None."""
    home = state_home()
    imagery = home / (flow.settings().get("CONSOLE_IMAGERY") or "operating/imagery")
    f = next((b / "logo.png" for b in (imagery, home / "bridge/console") if (b / "logo.png").is_file()), None)
    if f is None:
        return None
    try:
        with open(f, "rb") as fh:
            return f if fh.read(len(PNG)) == PNG else None
    except OSError:
        return None


def brand_view() -> BrandView:
    """La marque de la v1 : INSTANCE_NAME (guildery.conf, surchargé par instance.conf) et son logo ; sans logo lisible, l'icône de Debussy."""
    return BrandView(name=flow.settings().get("INSTANCE_NAME"), icon=BRAND_ICON if logo() else DEFAULT_ICON)


class Raw:
    """Ce dont un snapshot a été tiré (la même lecture) : les cartes et sessions de la v1, pour /api/card et /api/session."""

    def __init__(self, cards: list[dict], sessions: list[dict], snap: Snapshot, threads: dict[str, list[dict]]):
        self.cards = {c["id"]: c for c in cards}
        self.sessions = sessions
        self.snap = snap
        self.threads = threads


def _scan(path: Path, deep: bool = False, only_dirs: bool = False) -> list:
    """(nom, mtime, taille) des entrées d'un dossier (récursif si `deep`) : l'empreinte bon marché d'une source. Absent : []."""
    out: list = []
    try:
        with os.scandir(path) as it:
            for e in it:
                try:
                    isdir = e.is_dir(follow_symlinks=False)
                    if isdir and deep:
                        out.append((e.name, e.stat().st_mtime_ns))   # le dossier, puis ce qu'il contient
                        out.extend(_scan(Path(e.path), True))
                    elif not (only_dirs and not isdir):
                        st = e.stat()
                        out.append((e.name, st.st_mtime_ns, st.st_size))
                except OSError:
                    continue
    except OSError:
        pass
    return sorted(out)


def _stat(path: Path) -> list:
    try:
        st = path.stat()
        return [(path.name, st.st_mtime_ns, st.st_size)]
    except OSError:
        return []


class Source:
    """Le snapshot courant, recalculé seulement quand l'état a pu changer.

    Un JETON de changement bon marché (`token()` : mtime et taille des sources que le calcul lit, voir MAPPING.md § 18) est relevé au plus
    toutes les `ttl` secondes ; inchangé, le snapshot en cache est resservi sans calcul ; au plus toutes les `safety` secondes il est recalculé
    quand même (une source oubliée). Un recalcul se fait en arrière-plan, un à la fois : les lecteurs reçoivent le dernier snapshot
    (stale-while-revalidate) au lieu d'attendre ; seul le tout premier appel attend. `ttl == 0` : synchrone, toujours recalculé (les tests).
    `fresh()` (après une commande) recalcule tout de suite, en attendant un recalcul en cours.
    `rev` : parti de l'horloge au démarrage (comme Debussy, pour qu'un redémarrage ne repasse jamais sous la rev vue), puis +1 exactement
    quand le contenu change."""

    def __init__(self, ttl: float = 2.0, safety: float = 20.0):
        self.ttl, self.safety, self._lock, self._meta = ttl, safety, threading.Lock(), threading.Lock()
        self._rev, self._digest, self._at, self._raw = int(time.time() * 1000), None, 0.0, None
        self._tok, self._checked, self._busy = None, 0.0, False
        self.recomputes = 0                        # nombre de recalculs faits (tests, /api/health)
        self.last_compute_s: float | None = None   # durée du dernier recalcul (journal.py, /api/health)
        self.computed_mono: float | None = None    # quand il s'est terminé (monotonic) : l'âge du snapshot
        self.waiting = 0                           # threads qui attendent le verrou du snapshot (pendant un recalcul)
        self.running = 0   # toutes les sessions en cours de la machine (le pool, /api/host) ; sessionsRunning n'en compte qu'une partie

    def token(self) -> str:
        """L'empreinte des sources lues par compute() : messages (bridge/inbox, outbox), sessions, cadrages, journal des événements,
        file d'attente des Go, preuves déposées, rapports d'étude, contextes de production (contexts/*.json, lectures GitHub faites), la barre de l'instance (operating/sidebar.json), et les fichiers de operating/ (PAUSE, NO_IMPROVE, REMOTE_*, thèmes,
        modules, workflows…) et runtime/ (usage.json)."""
        home = state_home()
        instance_dir = Path(flow.settings().get("INSTANCE_DIR") or home)
        h = hashlib.sha1()
        for part in (_scan(home / "bridge/inbox", True), _scan(home / "bridge/outbox", True), _scan(home / "runtime/sessions"),
                     _scan(home / "memory/log/proposals"), _scan(home / "memory/log/cards"), _scan(home / "memory/log/events"),
                     _scan(home / "runtime/improve-queue"), _scan(home / "bridge/review"), _scan(home / "departments", only_dirs=True),
                     _scan(home / "operating"), _scan(home / "runtime/landing"), _stat(home / "runtime/usage.json"), _scan(instance_dir / "contexts"),
                     _stat(instance_dir / sidebar_mod.FILE),
                     production.version()):
            h.update(repr(part).encode())
        return h.hexdigest()

    def compute(self) -> Raw:
        t0 = time.monotonic()
        try:
            return self._compute()
        finally:
            self.last_compute_s = time.monotonic() - t0
            self.computed_mono = time.monotonic()

    def _acquire(self) -> None:
        self.waiting += 1
        try:
            self._lock.acquire()
        finally:
            self.waiting -= 1

    def _compute(self) -> Raw:
        msgs = [x.as_dict() for x in mail_mod.service().messages()]
        sess = sess_mod.records()
        orch = exchanges_mod.orchestrated()
        # Les sous-agents actifs du run `card-<id>` en cours (écart local n° 10) ; sess est récent d'abord : si une carte a plusieurs runs en cours, le premier (le plus récent) l'emporte.
        agents: dict[str, int] = {}
        for s in sess:
            if (cid := sess_mod.orchestrating_of(s)) and cid not in agents and (n := sess_mod.active_agents(s)) is not None:
                agents[cid] = n
        m = flow.get().modes.get(SELF)
        # Le Mode présence retient un Go tant que rien ne le suit au journal : la carte attend exprès, elle n'est pas calée.
        held = {cid for cid, j in orch.items() if m.focus and j.verdict == "go" and j.last_at == j.go_at}
        # Une carte orchestrée : son étape est celle du moteur (stage_of), son journal donne la phase et ce qu'elle attend du Director.
        cards = [c.data | ({"orch_step": c.step, "orch_ready": orch[c.id].ready, "orch_validated": orch[c.id].validated, "orch_phase": orch[c.id].phase or "",
                            "orch_reframing": (orch[c.id].reframing, iso(orch[c.id].reframing_at)) if orch[c.id].reframing else None,
                            "orch_awaiting": orch[c.id].awaiting == "director", "orch_validating": orch[c.id].validating,
                            "orch_agents": agents.get(c.id), "orch_held": c.id in held} if c.id in orch else {})
                 for c in flow.get().board()]
        themes = _themes()
        reframes: dict[str, int] = {}
        for x in msgs:
            if x["who"] == "director" and x["proposal"] and x["answer"] == "reframe":
                reframes[x["proposal"]] = reframes.get(x["proposal"], 0) + 1
        lands, threads = landing.by_slug(), thread_mod.index(msgs)
        self.running = sum(1 for s in sess if s["status"] == "running")
        # sessionsRunning est le compte de ce que /api/sessions liste (les sessions improve-<id>, sessions.listed met toujours
        # les sessions en cours dans la liste) : le compteur ne dit jamais plus ni moins que la liste.
        shown = sum(1 for s in sess_mod.exposed(sess) if s["status"] == "running")
        # Lus avant les vues : la PR d'une carte native donne son étape (steps.pr_of). Les contextes de production déclarés par l'instance (production.py) : sans eux, contextes, étapes et capacités sont ceux de « self ».
        prod = production.declared()
        natives = {c["id"] for c in cards if c.get("context")}
        prod_cards = [v for p in prod for v in production.cards_of(p, wait=self.ttl <= 0) if not production.adopts(v.task, natives)]
        marks = land.active_landings(state_home())
        pool = pool_mod.counts(sess)
        waits = supervision_mod.waits({k for k, j in orch.items() if j.awaiting}) if orch else {}
        runs = _runs_by_card(sess)
        views = {c["id"]: card_view(c, reframes.get(c["id"], 0), themes, lands, threads, marks, pool, waits, runs) for c in cards}
        produced = PRODUCED | ({"contexts", "production-board"} if prod else set())
        body = dict(
            contexts=[Context(id=SELF, label="Self", where=board_where(), cards=board_cards(), focus=m.focus, held=len(held) if m.focus else None), *production.context_views(prod)], steps=production.merge_steps(STEPS, prod),
            cards=[*(views[c["id"]] for c in cards), *prod_cards],
            versions=Versions(), incidents=[], capabilities=list(CAPABILITIES),
            unavailable=[f for f in FUTURE_FEATURES if f not in produced],
            # Les Réglages ne valent que par déclaration positive (providesFeature) : settings-read est nommé ici, toujours servi (settings.py).
            # `sidebar` : l'instance déclare une section de barre valable (sidebar.py), servie par GET /api/extensions.
            features=[*(["releases"] if rel_mod.available() else []), "settings-read", "extensions-registry", "roles-models", *(["voice"] if voice_mod.available() else []),
                      *(["sidebar"] if sidebar_mod.view([p.id for p in prod]) else [])],
            agents=agents_view(), sessionsRunning=shown, sessionsWhere={"local": shown, "cloud": 0},
            quota=quota_mod.quota_view(), stats=stats_mod.stats_view(cards, views, lands), brand=brand_view(),
        )
        digest = hashlib.sha1(json.dumps(Snapshot(rev=0, at="", **body).dump(), sort_keys=True).encode()).hexdigest()
        if digest != self._digest:
            self._digest, self._rev = digest, self._rev + (1 if self._digest is not None else 0)
        return Raw(cards, sess, Snapshot(rev=self._rev, at=now_iso(), **body), threads)

    def _recompute(self) -> Raw:
        """Un recalcul, sous le verrou (un seul à la fois). Le jeton est relevé AVANT : un changement pendant le calcul en provoque un autre."""
        tok = self.token()
        self._acquire()
        try:
            raw = self.compute()
            self._raw, self._at, self._tok, self._checked = raw, time.monotonic(), tok, time.monotonic()
            self.recomputes += 1
            return raw
        finally:
            self._lock.release()
            self._busy = False

    def _background(self) -> None:
        try:
            self._recompute()
        except Exception as e:   # noqa: BLE001 : le lecteur garde l'ancien snapshot ; la panne est dite dans le journal
            journal.emit("error", "recompute", exc=f"{type(e).__name__}: {e}"[:200])

    def pair(self) -> Raw:
        if self._raw is None or self.ttl <= 0:
            if self.ttl > 0 or self._raw is None:
                self._busy = True
            return self._recompute()
        now = time.monotonic()
        if not self._busy and now - self._checked >= self.ttl:
            with self._meta:   # un seul lecteur relève le jeton
                if not self._busy and now - self._checked >= self.ttl:
                    self._checked = now
                    if now - self._at >= self.safety or self.token() != self._tok:
                        self._busy = True
                        threading.Thread(target=self._background, name="snapshot-recompute", daemon=True).start()
        return self._raw

    def current(self) -> Snapshot:
        return self.pair().snap

    def fresh(self) -> Snapshot:
        """Le snapshot recalculé maintenant (après une écriture : le reçu porte la rev qui la contient)."""
        return self._recompute().snap

    def age_s(self) -> float | None:
        """L'âge du dernier snapshot calculé (None avant le premier) : sans rien recalculer."""
        return None if self.computed_mono is None else time.monotonic() - self.computed_mono


SOURCE = Source()
