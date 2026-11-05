"""GET /api/sessions, /api/session/:id et /api/session/:id/thread (contract/sessions.ts). Décision du Director (2026-10-30) : on n'expose
d'abord que les sessions `improve-<id>` (rôle du contrat `build`, `task` = l'id de la proposition) ; governor, dept-* et le reste restent HORS
liste, sans être simulés. Proposition 2026-11-04-d5 : la session qui TOURNE sur un fil `proposal-<id>` (AIOps qui cadre, rôles
dept-ops ou governor) est servie comme session de la carte <id>, rôle `cadrage`, tant qu'elle tourne seulement ; finie, elle sort de la liste.
Proposition 2026-11-05-d8 : le run `card-<id>` qui TOURNE (l'orchestrateur d'une carte) est servi comme session de la carte <id>, rôle `autre`, profil
`orchestration`, lui aussi tant qu'il tourne seulement : le tableau ne dit plus « À l'arrêt » d'une carte orchestrée. Source : `sessions()` de la v1 (runtime/sessions/*.json). Seul ce que le journal sait : début, fin,
coût, et `usage` (jetons et coût) quand bin/guildery _finish l'a écrit dans l'enregistrement ; absent pour les sessions d'avant.
Le fil (écart local n° 2) et l'usage : lus par Sessions.output (guildery.service.sessions), qui remplace factory.transcript et factory.events de la v1.
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path

from guildery.domain import run_reading
from guildery.domain.policy import Policy
from guildery.repository.settings import Settings
from guildery.service.sessions import SessionError, Sessions

from .paths import state_home
from .clock import parse, utc
from .models import SessionDetailView, SessionEventView, SessionStepView, SessionThreadView, SessionView, UsageView


LIST_MAX = 50   # contract.ts : « 50 au plus, plus récentes d'abord »
STATE_OF = {"running": "running", "done": "done", "failed": "failed", "lost": "failed", "stopped": "failed"}
ENDED_WORD = {"done": "terminée", "failed": "échouée", "lost": "perdue", "stopped": "arrêtée"}
PROFILE = "improve"
FRAMING_PROFILE = "cadrage"
ORCHESTRATION_PROFILE = "orchestration"
SELF = "self"
AGENTS_SCAN_MAX = 64   # sous-agents examinés par run (les plus récemment touchés), pour borner le coût d'une tuile


def task_of(role) -> str | None:
    """La carte que construit une session `improve-<id>` (son rôle) ; None pour tout autre rôle, une session de cadrage comprise."""
    m = re.fullmatch(r"improve-(.+)", role or "")
    return m[1] if m else None


def framing_of(s: dict) -> str | None:
    """La carte <id> que cadre une session qui tourne sur le fil `proposal-<id>` (le suffixe de tick ôté) ; None si elle ne tourne pas,
    si c'est une session improve-<id>, ou si son fil est un autre (une session dept-ops d'un autre fil ne se rattache à aucune carte)."""
    if s.get("status") != "running" or task_of(s.get("role")):
        return None
    m = re.fullmatch(r"proposal-(.+)", _TICK.sub("", s.get("thread") or ""))
    return m[1] if m else None


def orchestrating_of(s: dict) -> str | None:
    """La carte <id> qu'orchestre le run `card-<id>` (son rôle) tant qu'il tourne ; None sinon (fini, ou `card-` sans id)."""
    m = re.fullmatch(r"card-(.+)", s.get("role") or "")
    return m[1] if m and s.get("status") == "running" else None


def active_agents(s: dict) -> int | None:
    """Les sous-agents d'un run encore au travail : un `agent-*.meta.json` de <transcript>/subagents/ non marqué `finished`
    (la règle reste celle de run_reading.subagent) dont le .jsonl a bougé depuis le début du run. None sans `transcript`."""
    if not s.get("transcript"):
        return None
    d = Path(s["transcript"]).with_suffix("") / "subagents"
    try:
        since = parse(s["started_at"]).timestamp()
        metas = sorted(d.glob("agent-*.meta.json"), key=lambda p: p.stat().st_mtime, reverse=True)[:AGENTS_SCAN_MAX]
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return 0
    n = 0
    for m in metas:
        aid = m.name[len("agent-"):-len(".meta.json")]
        try:
            if (run_reading.subagent(aid, json.loads(m.read_text()), (), 0).finished is not True
                    and m.with_name(f"agent-{aid}.jsonl").stat().st_mtime >= since):
                n += 1
        except (OSError, ValueError):
            continue
    return n


def card_of(s: dict) -> str | None:
    """La carte d'une session exposée : celle qu'elle construit (improve-<id>), qu'elle orchestre (card-<id>) ou qu'elle cadre en ce moment (proposal-<id>)."""
    return task_of(s.get("role")) or orchestrating_of(s) or framing_of(s)


def exposed(sess: list[dict]) -> list[dict]:
    """Les sessions `improve-<id>`, et celles qui cadrent une carte tant qu'elles tournent, d'une lecture de sessions() (récentes d'abord,
    comme la v1) dont l'état se laisse dire. Les appelants qui filtrent par `task_of(role)` (fil de retours, nœuds de construction,
    métriques) n'y voient toujours que les sessions de construction."""
    return [s for s in sess if card_of(s) and s.get("id") and s.get("status") in STATE_OF]


def listed(sess: list[dict]) -> list[dict]:
    """La liste servie : toutes les sessions en cours (le compteur du snapshot en est le compte) puis les plus récentes, 50 au plus."""
    ex = exposed(sess)
    running = [s for s in ex if s["status"] == "running"]
    rest = [s for s in ex if s["status"] != "running"][: max(0, LIST_MAX - len(running))]
    return sorted(running + rest, key=lambda s: s.get("started_at") or "", reverse=True)


def usage_of(s: dict) -> UsageView | None:
    """`.usage` que bin/guildery _finish écrit dans l'enregistrement (Sessions.output : sessions() de la v1 ne le garde pas), une session
    finie seulement ; None quand il manque ou ne se laisse pas lire (jamais des jetons à zéro)."""
    if s.get("status") == "running" or not re.fullmatch(r"[\w.-]+", s.get("id") or ""):
        return None
    try:
        u = service().output(s["id"], steps=0, settle=False).session.usage
        return UsageView.model_validate(u) if isinstance(u, dict) else None
    except (SessionError, ValueError):   # ValidationError est une ValueError
        return None


def service() -> Sessions:
    """Les sessions de l'état lu (guildery.service.sessions), reconstruites à chaque appel : la conf se relit. La passerelle ne lance rien
    et ne règle rien (`settle=False` partout) : seul le tick ou bin/guildery écrit un enregistrement, d'où `supervised=False`."""
    home = state_home()
    return Sessions.for_tree(home, {**os.environ, "GUILDERY_HOME": str(home)}, supervised=False)


_FIELDS = ("id", "role", "status", "model", "model_id", "cost_usd", "turns", "started_at", "ended_at", "cwd", "resumed_from", "thread",
           "context_tokens", "context_window", "effort", "title", "agent", "session", "transcript", "budget_usd", "alert_usd",
           "budget_alert", "release")


def records() -> list[dict]:
    """Les enregistrements de session, récents d'abord, tels que la v1 les rend (`sessions()`) : les champs listés, `result` borné à 700,
    `scope` (celui de l'enregistrement, sinon ce que le rôle et le fil disent : items, dept), `worker` et `queued` (les messages que
    `bin/guildery tell` retient). Sans rien régler (`settle=False`)."""
    home = state_home()
    svc = service()
    policy = _policy(home)
    queued: dict[str, int] = {}
    tell = home / "runtime/tell"
    if tell.is_dir():
        queued = {d.name: sum(1 for _ in d.glob("*.md")) for d in tell.iterdir() if d.is_dir()}
    rows = []
    for s in svc.list(settle=False):
        r = s.raw
        key = r.get("session") if r.get("agent") else r.get("id")
        rows.append({k: r.get(k) for k in _FIELDS} | {"result": (r.get("result") or "")[:700], "scope": _scope_of(r, policy),
                                                       "worker": bool(r.get("worker")), "queued": queued.get(key, 0) if key else 0})
    return rows


def _policy(home: Path) -> Policy:
    """La politique de operating/workflows.json ; sans lui (ou mal formé), aucun rôle ne nomme de département ni d'item."""
    doc = Settings.load(home).operating("workflows")
    try:
        return Policy.from_docs(doc if isinstance(doc, dict) else {"version": 1, "threads": {}, "roles": [], "topic_owners": [], "issue_gestures": {}})
    except ValueError:
        return Policy.from_docs({"version": 1, "threads": {}, "roles": [], "topic_owners": [], "issue_gestures": {}})


def _scope_of(r: dict, policy: Policy) -> dict:
    """`scope_of` de la v1 : le périmètre enregistré, complété par le fil (son sujet, hors dept-*) et par les rôles de workflows.json."""
    sc = dict(r.get("scope") or {})
    role, thread = r.get("role") or "", r.get("thread") or ""
    dept, item = policy.role_scope(role)
    if not sc.get("items"):
        subj = _TICK.sub("", thread)
        sc["items"] = [subj] if subj and not subj.startswith("dept-") else ([item] if item else [])
    if not sc.get("dept"):
        sc["dept"] = dept
    return sc


_TICK = re.compile(r"-\d{8}-\d{6}$")


def session_view(s: dict) -> SessionView:
    t0, t1 = parse(s.get("started_at")), parse(s.get("ended_at"))
    kind = "build" if task_of(s["role"]) is not None else "orchestration" if orchestrating_of(s) else "cadrage"
    role, profile, step = {"build": ("build", PROFILE, "building"), "orchestration": ("autre", ORCHESTRATION_PROFILE, None),
                           "cadrage": ("cadrage", FRAMING_PROFILE, "framing")}[kind]
    out = dict(id=s["id"], task=card_of(s), role=role, profile=profile, state=STATE_OF[s["status"]], where="local",
               startedAt=utc(s.get("started_at")) or "", stepAtStart=step, context=SELF, usage=usage_of(s))
    if s["status"] != "running" and t1:
        out["finishedAt"] = utc(s["ended_at"])
        if t0 and t1 >= t0:
            out["durationMs"] = int((t1 - t0).total_seconds() * 1000)
    if STATE_OF[s["status"]] == "failed":
        out["error"] = f"session {ENDED_WORD[s['status']]}"
    model = s.get("model_id") or s.get("model")
    if isinstance(model, str) and model.strip():
        out["model"] = model.strip()
    return SessionView(**out)


def _num(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def cost_text(s: dict) -> str:
    """« 2,52 $ · 50 tours » d'après `cost_usd` et `turns` du journal de session ; vide quand il n'en dit rien (jamais un zéro supposé)."""
    parts = []
    if _num(s.get("cost_usd")):
        parts.append(f"{s['cost_usd']:.2f}".replace(".", ",") + " $")
    if _num(s.get("turns")) and isinstance(s["turns"], int):
        parts.append(f"{s['turns']} tour" + ("s" if s["turns"] > 1 else ""))
    return " · ".join(parts)


def detail_view(s: dict) -> SessionDetailView:
    v = session_view(s)
    events = [SessionEventView(at=v.startedAt, kind="started", text=f"session démarrée ({s['role']})")]
    if v.finishedAt:
        events.append(SessionEventView(at=v.finishedAt, kind="finished", text=f"session {ENDED_WORD[s['status']]}"))
        if v.error:
            events.append(SessionEventView(at=v.finishedAt, kind="error", text=v.error))
    cost, turns = s.get("cost_usd"), s.get("turns")
    if isinstance(cost, (int, float)) and not isinstance(cost, bool):
        text = f"coût {cost:.2f} USD" + (f" en {turns} tours" if isinstance(turns, int) and not isinstance(turns, bool) else "")
        events.append(SessionEventView(at=v.finishedAt or v.startedAt, kind="usage", text=text))
    return SessionDetailView(**v.model_dump(), events=events)


# Le fil : les mêmes bornes que /api/session?id= de la v1 (bin/console) : les 200 dernières étapes lues dans les 8 derniers Mo du transcript, chaque
# texte coupé à 400 caractères (un prompt ou une réponse) ou 160 (un appel d'outil ou son résultat). Sessions.output les porte ; le cache des
# transcripts relus (taille, mtime) est celui de ClaudeCli.
THREAD_STEPS = 200
THREAD_TAIL_BYTES = 8_000_000


def thread_steps(sid: str) -> list[SessionStepView]:
    """Les étapes du transcript de la session `sid` (un id d'enregistrement) ; [] sans transcript lisible."""
    try:
        out = service().output(sid, steps=THREAD_STEPS, tail_bytes=THREAD_TAIL_BYTES, settle=False)
    except SessionError:
        return []
    return [SessionStepView(at=utc(t.at) if isinstance(t.at, str) else None, kind=t.kind, text=t.text) for t in out.steps]


def thread_view(s: dict) -> SessionThreadView:
    """Le fil d'une session exposée : `live` tant qu'elle tourne (la console le relit alors toutes les 5 s), ses étapes."""
    return SessionThreadView(live=s["status"] == "running", steps=thread_steps(s["id"]))
