"""Les commandes du plan : `release-plan-add` (une release planifiée, sans branche) et `release-plan-order` (l'ordre des planifiées).

Elles n'écrivent que operating/release-plan.json (plan.py). `release-plan-budget` n'est pas servi : la v1 n'a pas de budget par release.
"""
from __future__ import annotations

import re
import secrets
import time

from .commands import Refused, refusal
from .plan import update_plan

TITLE_MAX = 200      # RELPRIO_MAX de la v1
PLAN_MAX = 200
_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
_BAD = re.compile(r"[\x00-\x1f\x7f]")


def _bad(message: str, field: str) -> Refused:
    return Refused(400, refusal("invalid", message, field))


def _text(raw: dict, field: str, required: bool) -> str | None:
    v = raw.get(field)
    if v is None and not required:
        return None
    if not isinstance(v, str):
        raise _bad(f"{field} : un texte", field)
    v = v.strip()
    if required and not v:
        raise _bad(f"{field} : un texte non vide", field)
    if len(v) > TITLE_MAX or _BAD.search(v):
        raise _bad(f"{field} : {TITLE_MAX} caractères au plus, sans saut de ligne", field)
    return v or None


def planned_ids(plan: dict) -> list[str]:
    """Les planifiées que la lecture montre (releases.py _planned_rows : id et nature valides), dans l'ordre du plan puis de création."""
    items = [p for p in plan.get("planned") or [] if isinstance(p, dict) and p.get("id") and p.get("type") in ("patch", "minor", "major")]
    want = [x for x in plan.get("order") or [] if isinstance(x, str)]
    items.sort(key=lambda p: want.index(p["id"]) if p["id"] in want else len(want))   # tri stable : à défaut, l'ordre de création
    return [p["id"] for p in items]


def add(raw: dict) -> dict:
    extra = set(raw) - {"kind", "type", "title", "direction"}
    if extra:
        raise _bad(f"{sorted(extra)[0]} : champ inconnu", sorted(extra)[0])
    if raw.get("type") not in ("patch", "minor", "major"):
        raise _bad("type : patch, minor ou major", "type")
    title, direction = _text(raw, "title", True), _text(raw, "direction", False)
    pid = f"p-{time.strftime('%Y%m%d%H%M%S', time.gmtime())}-{secrets.token_hex(3)}"

    def mutate(plan: dict) -> None:
        planned = plan.get("planned")
        if planned is None:
            planned = plan["planned"] = []
        if not isinstance(planned, list):
            raise Refused(503, refusal("unavailable", "le plan (operating/release-plan.json) a un champ « planned » illisible : rien n'est écrit"))
        if len(planned) >= PLAN_MAX:
            raise Refused(409, refusal("conflict", f"le plan compte déjà {PLAN_MAX} releases planifiées"))
        planned.append({"id": pid, "type": raw["type"], "title": title, **({"direction": direction} if direction else {}),
                        "createdAt": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})

    update_plan(mutate)
    return {"task": pid}


def order(raw: dict) -> dict:
    extra = set(raw) - {"kind", "ids"}
    if extra:
        raise _bad(f"{sorted(extra)[0]} : champ inconnu", sorted(extra)[0])
    ids = raw.get("ids")
    if not isinstance(ids, list) or len(ids) > PLAN_MAX or not all(isinstance(x, str) and _ID.match(x) for x in ids):
        raise _bad("ids : une liste d'identifiants", "ids")
    if len(set(ids)) != len(ids):
        raise _bad("ids : un identifiant deux fois", "ids")

    def mutate(plan: dict) -> None:
        if not isinstance(plan.get("planned") or [], list):
            raise Refused(503, refusal("unavailable", "le plan (operating/release-plan.json) a un champ « planned » illisible : rien n'est écrit"))
        if sorted(planned_ids(plan)) != sorted(ids):
            raise Refused(409, refusal("conflict", "la file a changé : recharge la page, puis range de nouveau", "ids"))
        plan["order"] = ids

    update_plan(mutate)
    return {"task": ids[0] if ids else "plan"}


HANDLERS = {"release-plan-add": add, "release-plan-order": order}
