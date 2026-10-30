"""Les métriques d'une carte (contract/detail.ts MetricView) : déterministes, tirées de ce que Guildery a de la carte,
comparées à la médiane des 20 dernières cartes livrées (une référence seulement quand au moins 5 l'ont mesurée).
Taille du changement (le diff atterri : fichiers, lignes ajoutées et supprimées) et coût des sessions
(`cost_usd` du journal de session). Rien d'autre : pas de jetons, pas de qualité devinée. `lower` partout : plus petit est mieux.
Seuils du contrat : warn au-delà de 1,5 × la référence, bad au-delà de 3 ×.
"""
from __future__ import annotations

import statistics

from . import diffs
from . import sessions as sess_mod
from . import v1
from .models import MetricView

WINDOW, MIN_CARDS = 20, 5


def _cost(runs: list[dict]) -> float | None:
    costs = [r["cost_usd"] for r in runs if isinstance(r.get("cost_usd"), (int, float)) and not isinstance(r.get("cost_usd"), bool)]
    return round(sum(costs), 4) if costs else None


def _values(diff, runs: list[dict]) -> dict[str, float]:
    out: dict[str, float] = {}
    if diff is not None:
        out["files"] = len(diff.files)
        out["added"] = sum(f.added for f in diff.files)
        out["removed"] = sum(f.removed for f in diff.files)
    if (c := _cost(runs)) is not None:
        out["cost"] = c
    return out


SPEC = [  # (id, libellé, unité, note)
    ("files", "Fichiers touchés", None, None),
    ("added", "Lignes ajoutées", None, None),
    ("removed", "Lignes supprimées", None, None),
    ("cost", "Coût des sessions", "$", "Somme des cost_usd des sessions de la carte."),
]


def state_of(value: float, ref: float | None) -> str:
    if not ref or ref <= 0:
        return "ok"
    return "bad" if value > 3 * ref else "warn" if value > 1.5 * ref else "ok"


def references(cards: list[dict], sessions: list[dict]) -> dict[str, float]:
    """La médiane de chaque mesure sur les 20 dernières cartes livrées, quand au moins 5 la portent."""
    done = sorted((c for c in cards if c["stage"] == "landed" and c.get("done_at")), key=lambda c: v1.load().parse_ts(c["done_at"]) or 0, reverse=True)[:WINDOW]
    by_task: dict[str, list[dict]] = {}
    for s in sess_mod.exposed(sessions):
        by_task.setdefault(sess_mod.task_of(s["role"]), []).append(s)
    seen: dict[str, list[float]] = {}
    for c in done:
        for k, v in _values(diffs.landed_diff(c["id"]), by_task.get(c["id"], [])).items():
            seen.setdefault(k, []).append(v)
    return {k: round(statistics.median(v), 2) for k, v in seen.items() if len(v) >= MIN_CARDS}


def metrics_of(raw: dict, runs: list[dict], diff, cards: list[dict], sessions: list[dict]) -> list[MetricView] | None:
    vals = _values(diff, runs)
    if not vals:
        return None
    ref = references(cards, sessions)
    out = []
    for mid, label, unit, note in SPEC:
        if mid not in vals:
            continue
        r = ref.get(mid)
        out.append(MetricView(id=mid, label=label, value=vals[mid], unit=unit, reference=r, direction="lower", state=state_of(vals[mid], r), note=note))
    return out
