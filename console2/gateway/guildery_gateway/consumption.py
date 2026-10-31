"""GET /api/consumption?days=N (contract/consumption.ts, ADR 0009 de Debussy) : une `ConsumptionRow` par session TERMINÉE de
`sessions()` de la v1 (toutes, pas seulement les improve-<id>), arrivée dans les N derniers jours (fenêtre glissante de N × 24 h, comme
`projectConsumption` de Debussy), les plus anciennes d'abord. Seul ce que le journal de session sait : début, fin, statut, modèle,
coût, tours. `queuedMs` et `quota` ne sont pas journalisés par session : absents, jamais devinés. Correspondance : MAPPING.md § 21.
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone

from . import v1
from .clock import iso
from .models import ConsumptionRow

DAYS_DEFAULT, DAYS_MAX = 7, 90
DAYS_RE = re.compile(r"\d+")
SELF = "self"
UNKNOWN = "inconnu"
OUTCOME = {"done": "ok", "failed": "failed", "lost": "failed", "stopped": "stopped"}   # `running` (et tout autre statut) : pas de ligne
CAUSE = {"stopped": "stopped", "lost": "lost"}   # `failed` ne dit pas pourquoi : pas de cause


def parse_days(raw: str | None) -> int | None:
    """`days` de la requête : absent → 7 ; un entier de 1 à 90 ; sinon None (400), comme src/gateway/http.ts de Debussy."""
    if raw is None:
        return DAYS_DEFAULT
    if not DAYS_RE.fullmatch(raw):
        return None
    n = int(raw)
    return n if 1 <= n <= DAYS_MAX else None


def activity(role: str | None, thread: str | None) -> str:
    """L'activité du contrat d'après le poste de usage_split.purpose (la ventilation du « Coût aujourd'hui » de la v1)."""
    role, thread = role or "", thread or ""
    poste = v1.load().usage_purpose(role, thread)
    if poste == "auto-guidage":
        return "orchestration"
    if poste == "conversation":
        return "discussion"
    if poste == "release":
        if role.startswith(("shaper", "grill")) or thread.startswith(("scope-", "grill-")):
            return "cadrage"
        if role.startswith(("review", "release-review")):
            return "review"
        return "production"
    if poste == "auto-amélioration":
        if role.startswith("improve-"):
            return "production"
        if role == "dept-ops" and thread.startswith("proposal-"):
            return "cadrage"
    return UNKNOWN   # « autre », et une session d'auto-amélioration que la règle ne nomme pas (governor sur proposal-*)


def _num(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def row(s: dict) -> ConsumptionRow | None:
    """La ligne d'une fiche terminée ; None si elle n'est pas terminée ou si début ou fin manquent (la durée est requise)."""
    outcome = OUTCOME.get(s.get("status"))
    m = v1.load()
    t0, t1 = m.parse_ts(s.get("started_at")), m.parse_ts(s.get("ended_at"))
    if outcome is None or t0 is None or t1 is None or t1 < t0:
        return None
    arrived = iso(t0)
    model = s.get("model")
    out = dict(day=arrived[:10], arrivedAt=arrived, context=SELF, task=s.get("thread") or s.get("role") or UNKNOWN,
               activity=activity(s.get("role"), s.get("thread")), model=model.strip() if isinstance(model, str) and model.strip() else UNKNOWN,
               place="local", durationMs=int((t1 - t0).total_seconds() * 1000), outcome=outcome, cause=CAUSE.get(s["status"]))
    if _num(s.get("cost_usd")):
        out["costUsd"] = s["cost_usd"]
    if isinstance(s.get("turns"), int) and not isinstance(s["turns"], bool):
        out["turns"] = s["turns"]
    return ConsumptionRow(**out)


def rows(sess: list[dict], days: int, now: datetime | None = None) -> list[ConsumptionRow]:
    """Les lignes des sessions arrivées depuis `now − days × 24 h`, les plus anciennes d'abord."""
    since = (now or datetime.now(timezone.utc)) - timedelta(days=days)
    parse = v1.load().parse_ts
    out = []
    for s in sess:
        t0 = parse(s.get("started_at")) if s.get("started_at") else None
        if t0 is not None and t0 >= since and (r := row(s)) is not None:
            out.append(r)
    return sorted(out, key=lambda r: r.arrivedAt)
