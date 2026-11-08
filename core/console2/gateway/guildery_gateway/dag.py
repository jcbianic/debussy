"""Le DAG de session d'une carte orchestrée (`GET /api/card/{task}/dag`, MAPPING.md § 29) : ce que la session `card-<id>` a fait, en nœuds
sur des couloirs et en arêtes. Le calcul est celui du domaine (`guildery.domain.card_dag.build`, pur) ; ce module en rassemble les entrées par des
appels publics, sans rien écrire : les enregistrements de rôle `card-<id>` (`sessions.records`), le transcript du dernier run et ses sous-agents
(`Sessions.output`, la même session Claude : tout le transcript), le journal (`exchanges.thread_of`), les événements `land.*` (`delivery.events_of`).
Gardé en cache (LRU de 16) tant que rien de cela ne change.

Le fil d'un sous-agent (`agent_thread`, `GET /api/card/{task}/agent/{agent}/thread`) : les 200 dernières étapes de `subagents/agent-<id>.jsonl`, lues dans
les 8 derniers Mo (les mêmes bornes que le fil d'une session, `sessions.thread_steps`). La lecture de la queue est dupliquée ici, à dessein : la
passerelle n'importe pas `guildery.repository.agent_runner` (plafond GATEWAY_REPOSITORY_REACH) et `Sessions.output` plafonne les sous-agents à 20 étapes.
Gardé en cache (LRU de 16) par (chemin, mtime, taille) du fichier."""
from __future__ import annotations

import json
import re
from collections import OrderedDict
from pathlib import Path
from datetime import datetime, timezone
from threading import Lock

from guildery.domain import card_dag, run_reading
from guildery.domain.moment import parse
from guildery.service.sessions import SessionError

from . import delivery, exchanges, sessions
from .clock import now_iso, utc
from .models import CardDagView, DagEdgeView, DagNodeView, DagRunView, DagStatsView, DagTokensView, DagToolView, SessionStepView, SessionThreadView

DAG_STEPS = 3000
DAG_TAIL_BYTES = 32_000_000
CACHE_MAX = 16
AGENT_ID = re.compile(r"[\w-]{1,64}")
AGENT_STEPS = 200
AGENT_TAIL_BYTES = 8_000_000
_EPOCH = datetime.min.replace(tzinfo=timezone.utc)

_cache: OrderedDict[tuple, CardDagView] = OrderedDict()
_lock = Lock()
_thread_cache: OrderedDict[tuple, list[SessionStepView]] = OrderedDict()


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
        digest=True if n.digest else None, step=n.step, phase=n.phase, title=n.title, brief=n.brief, returned=n.returned,
        artifacts=list(n.artifacts) or None, artifactsPartial=True if n.artifacts_partial else None, kept=n.kept,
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
    lands = delivery.events_of(task)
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
        _thread_cache.clear()


def _tail_lines(path: Path, max_bytes: int) -> list[str]:
    """Les lignes des `max_bytes` derniers octets du fichier, sa première ligne coupée écartée."""
    with path.open("rb") as f:
        size = f.seek(0, 2)
        cut = size > max_bytes
        f.seek(max(0, size - max_bytes))
        raw = f.read()
    lines = raw.decode(errors="replace").splitlines()
    return lines[1:] if cut else lines


def _agent_file(task: str, agent_id: str) -> Path | None:
    """`subagents/agent-<id>.jsonl` du dernier run de la carte ; None sans carte orchestrée, id mal formé, transcript inconnu ou fichier absent."""
    if not AGENT_ID.fullmatch(agent_id) or task not in exchanges.orchestrated():
        return None
    runs = _runs(task)
    transcript = runs[-1].get("transcript") if runs else None
    if not isinstance(transcript, str) or not transcript:
        return None
    folder = Path(transcript).with_suffix("") / "subagents"
    path = folder / f"agent-{agent_id}.jsonl"
    return path if path.parent == folder and path.is_file() else None


def _live(path: Path, task: str) -> bool:
    """L'agent tourne : son meta.json ne dit pas `finished` et le dernier run de la carte tourne."""
    try:
        meta = json.loads(path.with_suffix(".meta.json").read_text(errors="replace"))
    except (OSError, ValueError):
        meta = {}
    unfinished = isinstance(meta, dict) and meta.get("finished") is False
    runs = _runs(task)
    return unfinished and bool(runs) and runs[-1].get("status") == "running"


def agent_thread(task: str, agent_id: str) -> SessionThreadView | None:
    """Le fil, en lecture, d'un sous-agent du dernier run d'une carte orchestrée ; None si la carte, l'id ou le fichier n'existent pas."""
    path = _agent_file(task, agent_id)
    if path is None:
        return None
    try:
        st = path.stat()
        key = (str(path), st.st_mtime_ns, st.st_size)
        with _lock:
            steps = _thread_cache.get(key)
            if steps is not None:
                _thread_cache.move_to_end(key)
        if steps is None:
            steps = [SessionStepView(at=utc(t.at) if isinstance(t.at, str) else None, kind=t.kind, text=t.text)
                     for t in run_reading.steps(_tail_lines(path, AGENT_TAIL_BYTES), AGENT_STEPS)]
            with _lock:
                _thread_cache[key] = steps
                while len(_thread_cache) > CACHE_MAX:
                    _thread_cache.popitem(last=False)
    except OSError:
        return None
    return SessionThreadView(live=_live(path, task), steps=steps)
