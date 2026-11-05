"""Le DAG de session d'une carte orchestrée (`GET /api/card/{task}/dag`, MAPPING.md § 29) : ce que la session `card-<id>` a fait, en nœuds
sur des couloirs et en arêtes. Le calcul est celui du domaine (`guildery.domain.card_dag.build`, pur) ; ce module en rassemble les entrées par des
appels publics, sans rien écrire : les enregistrements de rôle `card-<id>` (`sessions.records`), le transcript du dernier run et ses sous-agents
(`Sessions.output`, la même session Claude : tout le transcript), le journal (`exchanges.thread_of`), les événements `land.*` (`landing.events_of`).
Gardé en cache (LRU de 16) tant que rien de cela ne change."""
from __future__ import annotations

from collections import OrderedDict
from pathlib import Path
from datetime import datetime, timezone
from threading import Lock

from guildery.domain import card_dag
from guildery.domain.moment import parse
from guildery.service.sessions import SessionError

from . import exchanges, landing, sessions
from .clock import now_iso
from .models import CardDagView, DagEdgeView, DagNodeView, DagRunView, DagStatsView, DagTokensView, DagToolView

DAG_STEPS = 3000
DAG_TAIL_BYTES = 32_000_000
CACHE_MAX = 16
_EPOCH = datetime.min.replace(tzinfo=timezone.utc)

_cache: OrderedDict[tuple, CardDagView] = OrderedDict()
_lock = Lock()


def _runs(task: str) -> list[dict]:
    rows = [r for r in sessions.records() if r.get("role") == f"card-{task}" and r.get("id") and r.get("started_at")]
    return sorted(rows, key=lambda r: parse(r["started_at"]) or _EPOCH)


def _signature(path: str | None) -> tuple | None:
    """(mtime_ns, taille) du transcript, et de ce que contient son dossier de sous-agents ; None sans transcript lisible (rien n'est gardé)."""
    if not path:
        return None
    try:
        st = Path(path).stat()
        sub = Path(path).with_suffix("") / "subagents"
        files = sorted((f.name, f.stat().st_mtime_ns, f.stat().st_size) for f in sub.iterdir()) if sub.is_dir() else []
    except OSError:
        return None
    return (st.st_mtime_ns, st.st_size, tuple(files))


def _view(task: str, dag: card_dag.Dag) -> CardDagView:
    runs = [DagRunView(n=r.n, session=r.id, startedAt=r.started_at, endedAt=r.ended_at, state=sessions.STATE_OF.get(r.status, "failed"), costUsd=r.cost_usd)
            for r in dag.runs]
    nodes = [DagNodeView(
        id=n.id, lane=n.lane, kind=n.kind, label=n.label, caption=n.caption or None, at=n.at, endedAt=n.ended_at, run=n.run,
        digest=True if n.digest else None, step=n.step, phase=n.phase, title=n.title, brief=n.brief, returned=n.returned, kept=n.kept,
        note=n.note, command=n.command, model=n.model, tools=[DagToolView(name=k, n=c) for k, c in n.tools] or None, calls=n.calls,
        transcript=n.transcript, waitFrom=n.wait_from, running=True if n.running else None,
        agentId=n.agent_id, costUsd=n.cost_usd, tokens=DagTokensView(**dict(n.tokens)) if n.tokens else None,
        costApprox=True if n.cost_partial else None) for n in dag.nodes]
    st = dag.stats
    return CardDagView(
        task=task, at=now_iso(), live=dag.live, partial=True if dag.partial else None, runs=runs, nodes=nodes,
        edges=[DagEdgeView(**{"from": e.source, "to": e.target, "kind": e.kind}) for e in dag.edges],
        stats=DagStatsView(durationMs=round(st.duration_s * 1000), agents=st.agents, agentMs=round(st.agent_s * 1000), waitMs=round(st.wait_s * 1000),
                           runs=st.runs, tools=st.tools, costUsd=st.cost_usd))


def dag_view(task: str) -> CardDagView | None:
    """Le DAG de la carte ; None si elle n'est pas orchestrée (ou inconnue)."""
    if task not in exchanges.orchestrated():
        return None
    entries = exchanges.thread_of(task)
    if entries is None:
        return None
    lands = landing.events_of(task)
    runs = _runs(task)
    last = runs[-1] if runs else None
    sig = _signature(last.get("transcript")) if last else None
    key = (task, last["id"], last.get("status"), sig, exchanges.fingerprint(task), len(lands)) if last and sig else None
    if key:
        with _lock:
            hit = _cache.get(key)
            if hit is not None:
                _cache.move_to_end(key)
                return hit.model_copy(update={"at": now_iso()})
    steps, subs, cost = (), (), None
    if last:
        try:
            out = sessions.service().output(last["id"], steps=DAG_STEPS, tail_bytes=DAG_TAIL_BYTES, settle=False)
            steps, subs, cost = out.steps, out.subagents, out.cost_usd
        except SessionError:
            pass
    rows = [dict(r) for r in runs]
    if rows and rows[-1].get("status") == "running" and rows[-1].get("cost_usd") is None:
        rows[-1]["cost_usd"] = cost
    view = _view(task, card_dag.build(task, rows, steps, subs, entries, lands))
    if key:
        with _lock:
            _cache[key] = view
            while len(_cache) > CACHE_MAX:
                _cache.popitem(last=False)
    return view


def forget() -> None:
    with _lock:
        _cache.clear()
