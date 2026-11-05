"""GET /api/postmortems?kind&instance&cause&since et GET /api/postmortems/{id} (SUP-17, contract-guildery/postmortems.ts) : les post-mortems
des task-masters retirés et les rapports du Board Master (memory/log/supervision/postmortems/, guildery.service.postmortems.Postmortems),
listés (les faits les plus récents d'abord, LIST_MAX au plus) ou un seul (son JSON tel qu'écrit et son markdown). Un rapport `facts-only`
n'a pas de jugement (la console le marque). Lecture seule. Un filtre invalide : Refused(400) qui nomme son champ ; un id inconnu : 404.

Le routeur et ses modèles vivent ici, à part de app.py et models.py : app.py l'inclut (`app.include_router`)."""
from __future__ import annotations

import os
import re
from datetime import datetime, timezone
from typing import Any, Literal

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from guildery.domain import incidents as rules
from guildery.domain import postmortem as pm_rules
from guildery.service.postmortems import Postmortems

from .clock import PARIS, iso, parse as when
from .commands import Refused, refusal
from .models import View
from .paths import CODE_ROOT, state_home

LIST_MAX = 200
INSTANCE = re.compile(r"tm-[a-z0-9]+-[1-9][0-9]*")
ID = re.compile(r"tm-[a-z0-9]+-[1-9][0-9]*|bm-[1-9][0-9]*")
DAY = re.compile(r"[0-9]{4}-[0-9]{2}-[0-9]{2}")


class PostmortemSummaryView(View):
    id: str
    kind: Literal["tm", "bm"]
    status: Literal["facts", "judged", "facts-only"]
    instance: str | None = None          # un rapport de task-master : son instance
    covers: list[str] | None = None      # un rapport du Board Master : les rapports qu'il couvre, dans l'ordre de leur scellé
    factsAt: str | None = None
    judgedAt: str | None = None
    sealedAt: str | None = None
    periodFrom: str | None = None
    periodTo: str | None = None
    cards: int
    landed: int
    episodes: int
    causes: list[str]
    outcomes: list[str]
    findings: int                        # les constats calculés (règles fixes)
    judged: bool                         # un jugement de modèle est là ; faux pour `facts` et `facts-only`


class PostmortemsView(View):
    n: int
    truncated: bool | None = None
    list: list[PostmortemSummaryView]


class PostmortemDetailView(View):
    summary: PostmortemSummaryView
    doc: dict[str, Any]                  # le JSON du rapport, tel qu'écrit (schéma v1 de guildery.domain.postmortem)
    md: str                              # son markdown (rendu de son JSON quand le fichier manque)


router = APIRouter()


def _now() -> datetime:
    return datetime.now(timezone.utc)


def service() -> Postmortems:
    return Postmortems.for_tree(CODE_ROOT, {**os.environ, "GUILDERY_HOME": str(state_home())})


def parse(kind: str | None, instance: str | None, cause: str | None, since: str | None):
    if kind is not None and kind not in ("tm", "bm"):
        raise Refused(400, refusal("invalid", "kind : tm ou bm", "kind"))
    if instance is not None and not INSTANCE.fullmatch(instance):
        raise Refused(400, refusal("invalid", "instance : tm-<board>-<n>", "instance"))
    if cause is not None and cause not in rules.CAUSES:
        raise Refused(400, refusal("invalid", "cause : " + ", ".join(rules.CAUSES), "cause"))
    at = None
    if since is not None:
        at = datetime.strptime(since, "%Y-%m-%d").replace(tzinfo=PARIS) if DAY.fullmatch(since) else when(since)
        if at is None:
            raise Refused(400, refusal("invalid", "since : un jour AAAA-MM-JJ ou un instant ISO", "since"))
    return kind, instance, cause, at


def _z(v) -> str | None:
    t = when(v) if isinstance(v, str) and v else None
    return iso(t) if t is not None else None


def summary(d: dict) -> PostmortemSummaryView:
    m = d.get("metrics") if isinstance(d.get("metrics"), dict) else {}
    ix = d.get("index") if isinstance(d.get("index"), dict) else {}
    period = ix.get("period") if isinstance(ix.get("period"), list) else []
    kind = "bm" if d.get("kind") == "bm" else "tm"
    status = d.get("status") if d.get("status") in pm_rules.STATUSES else "facts"
    return PostmortemSummaryView(
        id=str(d.get("id")), kind=kind, status=status, instance=d.get("instance") if kind == "tm" else None,
        covers=[str(c) for c in d.get("covers") or []] if kind == "bm" else None, factsAt=_z(d.get("facts_at")),
        judgedAt=_z(d.get("judged_at")), sealedAt=_z(d.get("sealed_at")), periodFrom=_z(period[0] if period else None),
        periodTo=_z(period[1] if len(period) > 1 else None), cards=int(m.get("cards") or 0), landed=int(m.get("landed") or 0),
        episodes=int(m.get("episodes") or 0), causes=[str(c) for c in ix.get("causes") or []],
        outcomes=[str(o) for o in ix.get("outcomes") or []], findings=len(d.get("findings") or []),
        judged=isinstance(d.get("judgment"), dict))


def view(kind=None, instance=None, cause=None, since=None) -> PostmortemsView:
    docs = service().list(kind=kind, instance=instance, cause=cause, since=since)
    return PostmortemsView(n=len(docs), truncated=len(docs) > LIST_MAX or None, list=[summary(d) for d in docs[:LIST_MAX]])


def detail(id: str) -> PostmortemDetailView | None:
    got = service().get(id) if ID.fullmatch(id or "") else None
    if got is None:
        return None
    return PostmortemDetailView(summary=summary(got["json"]), doc=got["json"], md=got["md"] or pm_rules.render(got["json"]))


def _respond(body, status: int = 200) -> JSONResponse:
    return JSONResponse(body, status_code=status, headers={"cache-control": "no-store"})


@router.get("/api/postmortems")
async def postmortems(kind: str | None = None, instance: str | None = None, cause: str | None = None,
                      since: str | None = None) -> JSONResponse:
    """Les post-mortems, filtrés (kind, instance : le sien et les rapports du Board Master qui le couvrent, cause, since). Lecture seule."""
    try:
        args = parse(kind, instance, cause, since)
    except Refused as r:
        return _respond(r.receipt, r.status)
    return _respond((await run_in_threadpool(view, *args)).dump())


@router.get("/api/postmortems/{id}")
async def postmortem(id: str) -> JSONResponse:
    """Un post-mortem : son résumé, son JSON et son markdown ; 404 quand il n'existe pas. Lecture seule."""
    d = await run_in_threadpool(detail, id)
    if d is None:
        return _respond(refusal("not-found", f"aucun post-mortem {id}", "id"), 404)
    return _respond(d.dump())
