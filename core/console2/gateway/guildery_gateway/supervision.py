"""Ce qu'une carte orchestrée attend du Director (SUP-5, `CardView.waitingDirector`, LOCAL-PATCHES.md n° 16) : lu du scan du superviseur
(guildery.service.supervision.Supervision.scan, en lecture seule), jamais recalculé ici, pour que la console et le superviseur disent toujours la
même chose. Une carte de classe `awaiting-director` ou `director-overdue` attend ; `overdue` est la seconde (attendue depuis SUP_WAIT_MIN alors que
le Director était présent à la console après la question). Le bouton de la console ne fait que mener au geste : rien ici ne relance ni ne répond.

`view()` : GET /api/supervision (SUP-12, contract-guildery/supervision.ts `SupervisionView`), la lecture de
guildery.service.supervision_board.SupervisionBoard mise sur le fil : clés en camelCase, instants en ISO UTC « Z », jamais un âge (la
console le calcule de `at` : la réponse ne change pas d'une minute à l'autre). Rien n'est écrit.

`detail(id)` : GET /api/supervision/instances/{id} (SUP-16), le détail d'un superviseur (SupervisionBoard.instance) sur le fil.

`send(to, text)` : POST /api/supervision/message (SUP-12), un message du Director à un task-master vivant ou au Board Master, un fichier
`from: director` de runtime/supervision/inbox/<to>/ (Supervision.post). Pour un task-master, la passerelle demande ensuite à
`bin/guildery supervise deliver <to>` de le lui montrer tout de suite, dans sa session (Supervision.wake(deliver=True) : tous les garde-fous du réveil
tiennent ; une reprise de sa session, pas un tour de plus au tick) ; si cela échoue ou est retenu, rien n'est perdu : le tick lit la boîte à
son prochain passage (guildery.domain.taskmaster_wake.decide : une boîte non vide réveille l'instance) ; tant que SUP_WAKE=off, rien ne se
passe et le message attend. Un message au Board Master attend dans sa boîte, non lu, tant que SUP_BM=off (son état `off`) ou que son prompt manque (`absent`) : il
est accepté quand même. Ce n'est pas une ligne du ledger (actions.jsonl ne compte que les
gestes des superviseurs). Refusé avant toute écriture : corps invalide ou destinataire inconnu (400), instance retirée ou
operating/NO_IMPROVE (409)."""
from __future__ import annotations

import json
import os
import re
import subprocess
from datetime import datetime, timezone

from guildery.repository.state_store import StateStore
from guildery.service.custody import Custody
from guildery.service.supervision import Supervision
from guildery.service.supervision_board import SupervisionBoard

from . import exchanges, journal
from .commands import Refused, refusal
from .clock import iso
from .models import SupervisorDetailView, SupervisionView, WaitingDirectorView
from .paths import CODE_ROOT, state_home

WAITING = ("awaiting-director", "director-overdue")
_said: set[str] = set()   # les erreurs de `waits()` déjà dites au journal (une fois chacune)


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _env() -> dict:
    return {**os.environ, "GUILDERY_HOME": str(state_home())}


def board() -> SupervisionBoard:
    return SupervisionBoard.for_tree(CODE_ROOT, _env(), clock=_now)


def wire(v):
    """La lecture du paquet sur le fil : clés snake_case en camelCase, datetimes en ISO « Z », valeurs None retirées (récursif)."""
    if isinstance(v, dict):
        return {re.sub(r"_([a-z])", lambda m: m[1].upper(), k): wire(x) for k, x in v.items() if x is not None}
    if isinstance(v, (list, tuple)):
        return [wire(x) for x in v]
    if isinstance(v, datetime):
        return iso(v)
    return v


def view() -> SupervisionView:
    return SupervisionView.model_validate(wire(board().overview()))


def detail(iid: str) -> SupervisorDetailView:
    """GET /api/supervision/instances/{id} (SUP-16) : SupervisionBoard.instance sur le fil (camelCase, instants « Z », les champs vides
    retirés). Refused(400) un id qui n'est pas celui d'un superviseur, Refused(404) un task-master que le registre ne connaît pas."""
    if not TO.fullmatch(iid or ""):
        raise Refused(400, refusal("invalid", "id : un task-master (tm-<board>-<n>) ou boardmaster", "id"))
    try:
        d = board().instance(iid)
    except KeyError:
        raise Refused(404, refusal("not-found", f"{iid} : aucun superviseur de ce nom")) from None
    for k in ("actions", "wakes", "asides"):
        d[k] = [{f: v for f, v in x.items() if v != "" or f in ("reason", "card", "q", "a", "text", "topic")} for x in d[k]]
    return SupervisorDetailView.model_validate(wire(d))


MESSAGE_MAX = 2000                  # caractères du texte
MESSAGE_BODY = 16 * 1024            # octets du corps
TO = re.compile(r"tm-[a-z0-9]+-[1-9][0-9]*|boardmaster")


def parse_message(raw: bytes) -> tuple[str, str]:
    """(to, text) d'un corps `{to, text}`, rien d'autre. Refused(400) sinon."""
    try:
        d = json.loads(raw)
    except ValueError:
        d = None
    if not isinstance(d, dict) or set(d) != {"to", "text"}:
        raise Refused(400, refusal("invalid", "message : {to, text} attendus, rien d'autre"))
    if not isinstance(d["to"], str) or not TO.fullmatch(d["to"]):
        raise Refused(400, refusal("invalid", "message : un task-master (tm-<board>-<n>) ou boardmaster", "to"))
    if not isinstance(d["text"], str) or not d["text"].strip():
        raise Refused(400, refusal("invalid", "message : un texte", "text"))
    if len(d["text"]) > MESSAGE_MAX:
        raise Refused(400, refusal("invalid", f"message : {MESSAGE_MAX} caractères au plus", "text"))
    return d["to"], d["text"].strip()


def send(to: str, text: str) -> dict:
    """Le message déposé : {ok, to, file (relatif à l'état), at}. Refused avant toute écriture."""
    home = state_home()
    if (home / "operating/NO_IMPROVE").exists():
        raise Refused(409, refusal("conflict", "auto-amélioration en pause (operating/NO_IMPROVE) : aucun message"))
    if to != "boardmaster":
        inst = next((i for i in Custody(home, StateStore(home)).registry().instances if i.id == to), None)
        if inst is None:
            raise Refused(400, refusal("invalid", f"{to} : aucun task-master de ce nom", "to"))
        if inst.retired_at is not None:
            raise Refused(409, refusal("conflict", f"{to} est retiré : écris au Board Master, ou au task-master vivant de la carte"))
    path = Supervision.for_tree(CODE_ROOT, _env(), clock=_now).post(to, text, sender="director")
    if to != "boardmaster":
        _deliver(home, to)
    return {"ok": True, "to": to, "file": str(path.relative_to(home)), "at": iso(_now())}


DELIVER_TIMEOUT_S = 20


def _deliver(home, to: str) -> None:
    """`bin/guildery supervise deliver <to>` du dépôt de l'état : le message qui vient d'être déposé montré au task-master dans sa session
    sans attendre le tick. Au mieux : une sortie 3 (SUP_WAKE pas `on`, un plafond, un réveil en cours) ou un échec ne change pas la réponse,
    le message est dans la boîte et le tick le montrera. La passerelle ne lance rien elle-même : la reprise est réglée par le superviseur."""
    try:
        subprocess.run([str(home / "bin/guildery"), "supervise", "deliver", to], capture_output=True, text=True, timeout=DELIVER_TIMEOUT_S,
                       stdin=subprocess.DEVNULL, env={**os.environ, "GUILDERY_HOME": str(home)}, cwd=str(home))
    except (OSError, subprocess.SubprocessError):
        pass


def scan(cards=None) -> list:
    """Le scan du superviseur sur l'état lu (GUILDERY_HOME = state_home()) ; `cards` donné, celles-là seulement."""
    return Supervision.for_tree(CODE_ROOT, _env()).scan(cards)


def waits(cards=None) -> dict[str, WaitingDirectorView]:
    """{carte: ce qu'elle attend du Director} ; {} sur toute erreur (le board reste lisible sans, l'erreur dite au journal une fois
    par erreur distincte : sinon chaque carte perd sa pastille sans trace). `cards` : les seules cartes à
    classer (celles dont le journal attend le Director : une autre n'est jamais awaiting-director ni director-overdue), le scan
    entier lisant les runs, les événements et les transcripts de chaque carte vivante à chaque recalcul du snapshot."""
    if cards is not None and not cards:
        return {}
    try:
        scans = scan(cards)
    except Exception as e:   # noqa: BLE001 : une source illisible ne coupe pas le snapshot
        why = f"{type(e).__name__}: {e}"[:200]
        if why not in _said:
            if len(_said) >= 64:   # borné : une erreur qui porte un instant ne fait pas grossir la passerelle
                _said.clear()
            _said.add(why)
            journal.emit("error", "supervision.waits", exc=why)
        return {}
    out: dict[str, WaitingDirectorView] = {}
    for s in scans:
        c = s.card_class
        if c.cls not in WAITING or c.since is None:
            continue
        since = iso(c.since)
        item = s.signals.wait_item   # the item's id (the class key adds when it opened)
        gesture, cta = exchanges.pending(c.card, exchanges.thread_of(c.card) or [], item, since)
        out[c.card] = WaitingDirectorView(since=since, item=item, gesture=gesture, cta=cta, overdue=True if c.cls == "director-overdue" else None)
    return out
