"""GET /api/incidents?days&cause&card&board&instance (SUP-12, contract-guildery/supervision.ts `IncidentsView`) : les incidents du journal
d'événements des `days` derniers jours de Paris (7 par défaut, 1 à 90), normalisés et une entrée par épisode
(guildery.service.supervision.Supervision.incidents), filtrés comme `bin/guildery incidents` ; la liste la plus récente d'abord, LIST_MAX au
plus, et l'agrégat de guildery.domain.incidents.aggregate sur tout ce qui passe les filtres (le même que `bin/guildery incidents --json`).
Un incident est une simple entrée, écrite une fois à la fermeture de son épisode : ce qui est ouvert se lit dans GET /api/supervision.
`instance` (SUP-16, la fiche d'un task-master sur le board) : les seuls incidents d'une carte de sa garde dont le `since` (à défaut
l'instant de fermeture) tombe dans la fenêtre de sa place, de son affectation à sa fin (maintenant pour une place vivante) ; un
task-master que le registre ne connaît pas est refusé comme un filtre invalide.
Lecture seule. Un filtre invalide : Refused(400) qui nomme son champ."""
from __future__ import annotations

import os
import re
from datetime import datetime, timezone

from guildery.domain import incidents as rules
from guildery.domain.incidents import Incident
from guildery.repository.state_store import StateStore
from guildery.service.custody import Custody
from guildery.service.supervision import Supervision

from .clock import iso, parse as when
from .commands import Refused, refusal
from .models import IncidentBucketView, IncidentCardCountView, IncidentRemedyView, IncidentsView, IncidentView
from .paths import CODE_ROOT, state_home

DAYS, DAYS_MAX, LIST_MAX = 7, 90, 200
CARD = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,39}")   # guildery.service.card_journal.ID
BOARD = re.compile(r"[a-z0-9][a-z0-9-]{0,31}")
INSTANCE = re.compile(r"tm-[a-z0-9]+-[1-9][0-9]*")   # guildery.domain.custody.ID
_ALL = (datetime.min.replace(tzinfo=timezone.utc), datetime.max.replace(tzinfo=timezone.utc))


def _now() -> datetime:
    return datetime.now(timezone.utc)


def supervision() -> Supervision:
    return Supervision.for_tree(CODE_ROOT, {**os.environ, "GUILDERY_HOME": str(state_home())}, clock=_now)


def parse(days: str | None, cause: str | None, card: str | None, board: str | None, instance: str | None = None
          ) -> tuple[int, str | None, str | None, str | None, str | None]:
    if days is not None and (not days.isdigit() or not 1 <= int(days) <= DAYS_MAX):
        raise Refused(400, refusal("invalid", f"days : entier entre 1 et {DAYS_MAX}", "days"))
    if cause is not None and cause not in rules.CAUSES:
        raise Refused(400, refusal("invalid", "cause : " + ", ".join(rules.CAUSES), "cause"))
    if card is not None and not CARD.fullmatch(card):
        raise Refused(400, refusal("invalid", "card : un identifiant de carte", "card"))
    if board is not None and not BOARD.fullmatch(board):
        raise Refused(400, refusal("invalid", "board : un nom de board (a-z, 0-9, -)", "board"))
    if instance is not None and (not INSTANCE.fullmatch(instance) or _instance(instance) is None):
        raise Refused(400, refusal("invalid", "instance : un task-master du registre (tm-<board>-<n>)", "instance"))
    return int(days) if days is not None else DAYS, cause, card, board, instance


def _instance(iid: str):
    home = state_home()
    return next((i for i in Custody(home, StateStore(home)).registry().instances if i.id == iid), None)


def _custody(iid: str):
    """Le test d'un incident pour la garde de `iid` : sa carte dans une de ses places, son début dans la fenêtre de celle-ci."""
    inst = _instance(iid)
    now = _now()
    windows = [(s.card, s.assigned_at, s.ended_at or now) for s in (inst.slots if inst else ())]

    def held(i: Incident) -> bool:
        t = i.since or i.at
        t = when(t) if isinstance(t, str) else t
        return t is not None and any(c == i.card and a <= t <= e for c, a, e in windows)
    return held


def view(days: int, cause: str | None = None, card: str | None = None, board: str | None = None, instance: str | None = None) -> IncidentsView:
    held = _custody(instance) if instance is not None else (lambda i: True)
    found = [i for i in supervision().incidents(days)
             if (cause is None or i.cause == cause) and (card is None or i.card == card) and (board is None or i.board == board) and held(i)]
    agg = rules.aggregate(found, *_ALL)
    listed = sorted((i for i in found if i.at is not None), key=lambda i: i.at, reverse=True)[:LIST_MAX]
    return IncidentsView(days=days, n=agg["n"], truncated=agg["n"] > LIST_MAX or None, list=[_incident(i) for i in listed],
                         byCause=_buckets(agg["by_cause"]), byStep=_buckets(agg["by_step"]))


def _when(v) -> str | None:
    if isinstance(v, datetime):
        return iso(v)
    t = when(v) if isinstance(v, str) and v else None
    return iso(t) if t is not None else None


def _incident(i: Incident) -> IncidentView:
    remedies = [IncidentRemedyView(at=_when(r.get("at")), by=str(r.get("by") or ""), act=str(r.get("act") or ""),
                                   run=r["run"] if isinstance(r.get("run"), str) and r["run"] else None) for r in i.remedies]
    return IncidentView(at=_when(i.at), kind=i.kind, cause=i.cause, v=i.v, episode=i.episode or None, board=i.board or None,
                        card=i.card or None, step=i.step or None, detail=i.detail or None, since=_when(i.since), until=_when(i.until),
                        durationS=i.duration_s, detectedBy=i.detected_by or None, remedies=remedies, outcome=i.outcome)


def _buckets(by: dict) -> list[IncidentBucketView]:
    return [IncidentBucketView(key=k, n=b["n"], p50S=b["p50_s"], p90S=b["p90_s"], remediedPct=b["remedied_pct"], outcomes=b["outcomes"],
                               topCards=[IncidentCardCountView(card=c, n=n) for c, n in b["top_cards"]]) for k, b in by.items()]
