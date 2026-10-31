"""GET /api/sessions et /api/session/:id (contract/sessions.ts). Décision du Director (2026-10-30) : on n'expose d'abord que les
sessions `improve-<id>` (rôle du contrat `build`, `task` = l'id de la proposition) ; governor, dept-* et le reste restent HORS
liste, sans être simulés. Source : `sessions()` de la v1 (runtime/sessions/*.json). Seul ce que le journal sait : début, fin,
coût, et `usage` (jetons et coût) quand bin/guildery _finish l'a écrit dans l'enregistrement ; absent pour les sessions d'avant.
"""
from __future__ import annotations

import json
import re

from . import v1
from .clock import utc
from .models import SessionDetailView, SessionEventView, SessionView, UsageView

LIST_MAX = 50   # contract.ts : « 50 au plus, plus récentes d'abord »
STATE_OF = {"running": "running", "done": "done", "failed": "failed", "lost": "failed", "stopped": "failed"}
ENDED_WORD = {"done": "terminée", "failed": "échouée", "lost": "perdue", "stopped": "arrêtée"}
PROFILE = "improve"
SELF = "self"


def task_of(role) -> str | None:
    m = re.fullmatch(r"improve-(.+)", role or "")
    return m[1] if m else None


def exposed(sess: list[dict]) -> list[dict]:
    """Les sessions `improve-<id>` d'une lecture de sessions() (récentes d'abord, comme la v1) dont l'état se laisse dire."""
    return [s for s in sess if task_of(s.get("role")) and s.get("id") and s.get("status") in STATE_OF]


def listed(sess: list[dict]) -> list[dict]:
    """La liste servie : toutes les sessions en cours (le compteur du snapshot en est le compte) puis les plus récentes, 50 au plus."""
    ex = exposed(sess)
    running = [s for s in ex if s["status"] == "running"]
    rest = [s for s in ex if s["status"] != "running"][: max(0, LIST_MAX - len(running))]
    return sorted(running + rest, key=lambda s: s.get("started_at") or "", reverse=True)


def usage_of(s: dict) -> UsageView | None:
    """`.usage` que bin/guildery _finish écrit dans l'enregistrement runtime/sessions/<id>.json (sessions() de la v1 ne le garde pas :
    relu ici, une session finie seulement) ; None quand il manque ou ne se laisse pas lire (jamais des jetons à zéro)."""
    if s.get("status") == "running" or not re.fullmatch(r"[\w.-]+", s.get("id") or ""):
        return None
    try:
        u = json.loads((v1.load().SESSIONS / f"{s['id']}.json").read_text()).get("usage")
        return UsageView.model_validate(u) if isinstance(u, dict) else None
    except (OSError, ValueError, AttributeError):   # ValidationError est une ValueError
        return None


def session_view(s: dict) -> SessionView:
    t0, t1 = v1.load().parse_ts(s.get("started_at")), v1.load().parse_ts(s.get("ended_at"))
    out = dict(id=s["id"], task=task_of(s["role"]), role="build", profile=PROFILE, state=STATE_OF[s["status"]], where="local",
               startedAt=utc(s.get("started_at")) or "", stepAtStart="building", context=SELF, usage=usage_of(s))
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
