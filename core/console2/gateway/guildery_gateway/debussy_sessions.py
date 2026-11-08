"""/api/debussy/sessions : les sessions du module isolé `debussy` (ADR 0013) pour le Director, depuis la console : en créer une, lister
celles qui tournent avec toutes leurs propriétés, en ouvrir une (ses runs, ses messages, la fin de son transcript), lui écrire, l'arrêter.

  GET  /api/debussy/sessions?all=1&status=&role=&kind=&requester=&context=&cwd=&limit=   {sessions: SessionRow[], capacity}
  GET  /api/debussy/sessions/{name}?steps=N                                              {session, runs, messages, steps}
  POST /api/debussy/sessions               {role, prompt, name?, cwd?, model?, effort?, budget?, tools?, items?, release?, dept?,
                                            context?, board?, thread?}                    Told
  POST /api/debussy/sessions/{name}/message {text}                                       Told
  POST /api/debussy/sessions/{name}/stop    {reason?, drain?}                                  {session: SessionRow}

Le service est `debussy.service.sessions.Sessions`, reconstruit à chaque requête (`sessions()`) sur l'arbre du code et l'état lu, l'appelant
`engine("console")` : il parle en Director. Les lectures sur une instance `readonly`. Avant une liste, un passage du moteur (`Tick.sweep`) au plus
toutes les 5 s par processus, pour qu'un processus mort se lise `lost` et que les messages en attente partent ; son échec ne fait jamais
échouer la liste. Les écritures passent les gardes de /api/command (app.guard_write : Origin absente, Host local, JSON, accès, session).
Un refus est un reçu `refusal(...)` de commands.py, plus `cause` et `reason` (SessionError 1 -> 404, ou 502 quand le lancement a échoué,
2 -> 400, 3 -> 403, 4 -> 409). Rien ici ne touche à la v1 (sessions.py, pool.py) ni au `Sessions` de guildery."""
from __future__ import annotations

import json
import os
import threading
import time
import uuid
from dataclasses import dataclass
from typing import Any, Optional

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from starlette.concurrency import run_in_threadpool

from debussy.domain.session_ledger import Caller, Message, Run, SessionEntry, engine
from debussy.service.agent_ops import ListQuery, Start, Stop, Tell
from debussy.service.session_tick import Tick
from debussy.service.sessions import SessionError, Sessions, Told, View

from .commands import Refused, refusal
from .paths import CODE_ROOT, state_home

router = APIRouter()

ACTIVE = ("held", "starting", "running")   # la liste sans all=1 ni status
STEPS_DEFAULT, STEPS_MAX = 60, 400
SWEEP_EVERY_S = 5.0
CODES = {1: (404, "not-found"), 2: (400, "invalid"), 3: (403, "conflict"), 4: (409, "conflict")}
START_FIELDS = ("role", "cwd", "model", "effort", "budget", "tools", "items", "release", "dept", "context", "board", "thread")

_swept_at: Optional[float] = None
_sweep_lock = threading.Lock()
_clock = time.monotonic


def sessions(readonly: bool = False) -> Sessions:
    """Les sessions de l'état lu, sur l'arbre du code de la passerelle ; l'appelant est la console (le Director)."""
    home = state_home()
    return Sessions.for_tree(CODE_ROOT, {**os.environ, "GUILDERY_HOME": str(home)}, readonly=readonly, caller=engine("console"))


# ------------------------------------------------------------------ les formes (camelCase, ISO, null)

def _caller(c: Caller) -> dict:
    return {"kind": c.kind, "session": c.session, "role": c.role, "entry": c.entry}


def run_row(r: Run) -> dict:
    return {"id": r.id, "n": r.n, "status": r.status, "startedAt": r.started_at, "endedAt": r.ended_at, "costUsd": r.cost_usd,
            "turns": r.turns, "pid": r.pid, "resumedFrom": r.resumed_from, "exitCode": r.exit_code, "lostCause": r.lost_cause,
            "contextTokens": r.context_tokens, "contextWindow": r.context_window, "modelId": r.model_id,
            "budgetExceeded": r.budget_exceeded, "budgetAlert": r.budget_alert, "requestedBy": _caller(r.requested_by), "result": r.result}


def message_row(m: Message) -> dict:
    return {"id": m.id, "at": m.at, "sender": m.sender, "body": m.body, "awaited": m.awaited, "state": m.state, "run": m.run,
            "deliveredAt": m.delivered_at}


def step_row(s: Any) -> dict:
    return {"kind": s.kind, "at": s.at, "text": s.text, "ref": getattr(s, "ref", "")}


def session_row(v: View, runs_count: int, pending: int) -> dict:
    e: SessionEntry = v.entry
    closed = None if not e.closed else {"at": e.closed_at, "by": _caller(e.closed_by), "reason": e.closed_reason, "note": e.closed_note}
    return {"id": e.id, "name": e.name, "role": e.role, "kind": e.kind, "backend": e.backend, "status": e.status, "startedAt": e.started_at,
            "endedAt": e.ended_at, "costUsd": e.cost_usd, "budgetUsd": e.budget_usd, "alertUsd": e.alert_usd, "model": e.model,
            "modelRole": e.model_role, "effort": e.effort, "tools": None if e.tools is None else ",".join(e.tools), "cwd": e.cwd,
            "title": e.title, "context": e.context, "board": e.board, "release": e.release, "dept": e.dept, "thread": e.thread,
            "items": list(e.items), "worker": e.worker, "cloudUrl": e.cloud_url, "branch": e.branch, "requester": _caller(e.requester),
            "closed": closed, "runsCount": runs_count, "pending": pending, "running": v.running, "result": v.result,
            "latestRun": run_row(v.run) if v.run is not None else None}


def told_row(t: Told) -> dict:
    return {"outcome": t.outcome, "session": t.session, "run": t.run, "n": t.n, "cause": t.cause, "reason": t.reason}


def _counts(svc: Sessions, session: str) -> tuple[int, int]:
    """(runs, messages en attente) d'une session : ce que la liste de `Sessions` ne donne pas."""
    v = svc.get(session)
    return len(v.runs), len(v.pending)


def _messages(svc: Sessions, session: str) -> list[Message]:
    """Tous les messages d'une session (en attente et lus), les plus anciens d'abord. `Sessions.get` ne rend que ceux en attente : la table
    `messages` du registre est lue ici, en lecture seule (le registre n'a pas encore de lecteur public des messages lus)."""
    from debussy.repository.session_store import _message
    ledger = svc._ledger   # noqa: SLF001 (comme session_tick.parts_of)
    return [_message(r) for r in ledger._db.execute("SELECT * FROM messages WHERE session_id=? ORDER BY id", (session,))]   # noqa: SLF001


# ------------------------------------------------------------------ les refus

def _respond(body, status: int = 200) -> JSONResponse:
    return JSONResponse(body, status_code=status, headers={"cache-control": "no-store"})


def _session_refused(e: SessionError, launch: bool = False) -> Refused:
    status, code = (502, "unavailable") if launch and e.code == 1 else CODES.get(e.code, (409, "conflict"))
    return Refused(status, {**refusal(code, e.reason), "cause": e.cause, "reason": e.reason})


def _invalid(e: ValidationError | ValueError | str) -> Refused:
    if isinstance(e, ValidationError):
        err = e.errors()[0]
        field = ".".join(str(x) for x in err.get("loc", ()))
        message = f"{field} : {err.get('msg', '')}" if field else str(err.get("msg", ""))
        return Refused(400, {**refusal("invalid", message, field or None), "cause": "", "reason": message})
    return Refused(400, {**refusal("invalid", str(e)), "cause": "", "reason": str(e)})


async def _body(request: Request) -> dict:
    """Les gardes de /api/command puis le corps JSON (un objet)."""
    from . import app as app_mod   # au moment de la requête : app.py importe ce module
    await app_mod.guard_write(request)
    raw = await app_mod.read_body(request)
    try:
        data = json.loads(raw or b"{}")
    except ValueError:
        raise _invalid("corps JSON illisible") from None
    if not isinstance(data, dict):
        raise _invalid("un objet JSON attendu")
    return data


# ------------------------------------------------------------------ le passage du moteur

def _sweep() -> None:
    """Un `Tick.sweep()` au plus toutes les SWEEP_EVERY_S secondes par processus ; jamais une erreur."""
    global _swept_at
    with _sweep_lock:
        now = _clock()
        if _swept_at is not None and now - _swept_at < SWEEP_EVERY_S:
            return
        _swept_at = now
    try:
        Tick.for_tree(CODE_ROOT, sessions=sessions(), warn=lambda text: None).sweep()
    except Exception:   # noqa: BLE001 : un passage raté ne fait jamais échouer une lecture
        pass


# ------------------------------------------------------------------ les routes

@dataclass(frozen=True)
class _Query:
    every: bool
    status: str
    q: dict


def _query(request: Request) -> _Query:
    p = request.query_params
    try:
        limit = int(p.get("limit") or 0)
        q = ListQuery(role=p.get("role", ""), kind=p.get("kind", ""), requester=p.get("requester", ""), context=p.get("context", ""),
                      cwd=p.get("cwd", ""), limit=limit)
    except ValidationError as e:
        raise _invalid(e) from None
    except ValueError:
        raise _invalid("limit : un entier") from None
    return _Query(p.get("all", "") not in ("", "0", "false"), p.get("status", ""), q.model_dump(exclude_defaults=True))


def _list(query: _Query) -> dict:
    _sweep()
    svc = sessions(readonly=True)
    q, limit = dict(query.q), query.q.get("limit", 0)
    if query.status or query.every:
        listing = svc.list(status=query.status, **q)
        found = listing.sessions
    else:
        parts = [svc.list(status=s, **q) for s in ACTIVE]
        listing = parts[0]
        found = tuple(sorted((v for p in parts for v in p.sessions), key=lambda v: (v.entry.started_at, v.entry.id), reverse=True))
        found = found[:limit] if limit else found
    cap = listing.capacity
    return {"sessions": [session_row(v, *_counts(svc, v.entry.id)) for v in found],
            "capacity": {"workers": cap.workers, "cap": cap.cap, "waiting": cap.waiting, "saturation": cap.saturation}}


@router.get("/api/debussy/sessions")
async def list_sessions(request: Request) -> JSONResponse:
    try:
        return _respond(await run_in_threadpool(_list, _query(request)))
    except SessionError as e:
        r = _session_refused(e)
        return _respond(r.receipt, r.status)
    except Refused as r:
        return _respond(r.receipt, r.status)


def _detail(name: str, steps: int) -> dict:
    svc = sessions(readonly=True)
    v = svc.get(name, steps=steps)
    return {"session": session_row(v, len(v.runs), len(v.pending)), "runs": [run_row(r) for r in v.runs],
            "messages": [message_row(m) for m in _messages(svc, v.entry.id)], "steps": [step_row(s) for s in v.steps]}


@router.get("/api/debussy/sessions/{name}")
async def show_session(name: str, request: Request) -> JSONResponse:
    try:
        raw = request.query_params.get("steps")
        try:
            steps = STEPS_DEFAULT if raw in (None, "") else int(raw)
        except ValueError:
            raise _invalid("steps : un entier") from None
        if not 0 <= steps <= STEPS_MAX:
            raise _invalid(f"steps : de 0 à {STEPS_MAX}")
        return _respond(await run_in_threadpool(_detail, name, steps))
    except SessionError as e:
        r = _session_refused(e)
        return _respond(r.receipt, r.status)
    except Refused as r:
        return _respond(r.receipt, r.status)


def _create(name: str, prompt: str, start: Start) -> dict:
    try:
        existing = sessions(readonly=True).get(name).entry
    except SessionError:
        existing = None
    if existing is not None and not existing.closed:
        raise Refused(409, {**refusal("conflict", f"une session {name} existe ({existing.id[:8]}) : écris-lui"), "cause": "",
                            "reason": f"a session named {name} exists"})
    try:
        return told_row(sessions().tell(name, prompt, start=start))
    except SessionError as e:
        raise _session_refused(e, launch=True) from None


@router.post("/api/debussy/sessions")
async def create_session(request: Request) -> JSONResponse:
    try:
        data = await _body(request)
        extra = [k for k in data if k not in (*START_FIELDS, "prompt", "name")]
        if extra:
            raise _invalid(f"champ inconnu : {extra[0]}")
        prompt, name = data.get("prompt"), data.get("name")
        if not isinstance(prompt, str) or not prompt.strip():
            raise _invalid("prompt : un texte non vide")
        if name is not None and (not isinstance(name, str) or not name):
            raise _invalid("name : un texte")
        try:
            start = Start(**{k: v for k, v in data.items() if k in START_FIELDS})
        except ValidationError as e:
            raise _invalid(e) from None
        name = name or f"{start.role}@{uuid.uuid4().hex[:6]}"   # `@` : une session qui survit à son run (on peut lui écrire ensuite)
        return _respond(await run_in_threadpool(_create, name, prompt, start))
    except Refused as r:
        return _respond(r.receipt, r.status)


def _tell(name: str, text: str) -> dict:
    try:
        sessions(readonly=True).get(name)
    except SessionError as e:
        raise _session_refused(e) from None
    try:
        return told_row(sessions().tell(name, text))
    except SessionError as e:
        raise _session_refused(e, launch=True) from None


@router.post("/api/debussy/sessions/{name}/message")
async def message_session(name: str, request: Request) -> JSONResponse:
    try:
        data = await _body(request)
        if set(data) - {"text"}:
            raise _invalid(f"champ inconnu : {sorted(set(data) - {'text'})[0]}")
        try:
            req = Tell(name=name, text=data.get("text") if isinstance(data.get("text"), str) else "")
        except ValidationError as e:
            raise _invalid(e) from None
        return _respond(await run_in_threadpool(_tell, req.name, req.text))
    except Refused as r:
        return _respond(r.receipt, r.status)


def _stop(name: str, reason: str, drain: bool) -> dict:
    try:
        v = sessions().stop(name, reason=reason, drain=drain)
        return {"session": session_row(v, len(v.runs), len(v.pending))}
    except SessionError as e:
        raise _session_refused(e) from None


@router.post("/api/debussy/sessions/{name}/stop")
async def stop_session(name: str, request: Request) -> JSONResponse:
    try:
        data = await _body(request)
        try:
            req = Stop(name=name, **data)
        except (ValidationError, TypeError) as e:
            raise _invalid(e if isinstance(e, ValidationError) else str(e)) from None
        return _respond(await run_in_threadpool(_stop, req.name, req.reason, req.drain))
    except Refused as r:
        return _respond(r.receipt, r.status)
