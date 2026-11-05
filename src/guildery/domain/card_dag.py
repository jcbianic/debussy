"""guildery.domain.card_dag: the DAG of an orchestrated card's session, pure.

One session (the card's orchestrator, `card-<id>`) runs in several runs (the first one, then a resume each time the
Director answers or the engine wakes it) and delegates to native subagents. `build` reads what the card left (the
runs' records, the transcript's steps, the subagents' files, the card's journal, bin/land's events) and says it as
nodes on lanes, and the edges between them:

    director       the Director's gestures (armed, answers); `wait_from` says what each one waited for
    orchestrator   the session: where each run starts, what it writes in the journal, what it keeps of an agent (`digest`)
    po ... prover  the subagents (AGENT_LANES, by agent type), `other` for a type the table does not know
    land           the tick and bin/land

Edges: the chronological chain of the spine (every node but the agents), `dispatch` from the spine node before an
agent's call to the agent, `return` from the agent to its digest. `kind` of an edge: `edge_kind`.

No I/O, no clock: the caller passes the runs (records of runtime/sessions, dicts), the `Step`s of the last run's
transcript (the same Claude session, so all of it), the `Subagent`s, the journal's lines and the land.* events.
Every text is already bounded by `run_reading` and the journal (an agent node's brief and return, whole with their line
breaks, are bounded at 8000 by `run_reading`, its artifacts at 50); `NODES_MAX` bounds the nodes.
"""
from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field, replace
from datetime import datetime, timezone
from unicodedata import normalize

from . import card_log, moment
from .run_reading import Step, Subagent

LANES = ("director", "orchestrator", "po", "architect", "planner", "implementer", "reviewer", "prover", "land", "other")
AGENT_LANES = {"card-po": "po", "card-architect": "architect", "card-planner": "planner", "card-implementer": "implementer",
               "card-reviewer": "reviewer", "card-prover": "prover"}
_AGENT_SET = frozenset(AGENT_LANES.values()) | {"other"}
NODES_MAX = 400
CAPTION_MAX = 28
NOTE_MAX = 400
LONG_AGENT_S = 600          # an agent this long says its duration in its caption
_EPOCH = datetime.min.replace(tzinfo=timezone.utc)
_LAND_CODE = {"worktree": 1, "lock": 1, "usage": 1, "conflict": 2, "test": 3, "tests": 3}   # bin/land's exit codes by reason
_VERDICT = {"go": ("Go", "go-sent"), "validate": ("Valide", "go-sent"), "refuse": ("Refus", "go-sent"), "reframe": ("Ajuster", "framing"),
            "close": ("Rejet", "closed"), "later": ("Plus tard", None)}
# The box of a digest names the card's step where the orchestrator read an agent's return (62 px: 9 characters at most):
# the journal's last `phase` label, by its prefix (without case or accents); before any phase, the stage tells.
_STEP_BOX = (("cadrage", "Cadrage"), ("conception", "Concept."), ("plan", "Plan"), ("implementation", "Dév."), ("revue", "Revue"),
             ("relecture", "Revue"), ("preuve", "Preuves"))
_STEP_KEPT = "Retenu"     # a phase the table does not know, or a stage past the framing before any phase
_FRAMING = ("", "framing", "awaiting-verdict")
# Whose return the orchestrator kept, with its article, by the agent's label (its type without `card-`); `de {label}` otherwise.
_SOURCE = {"po": "du product owner", "architect": "de l'architecte", "planner": "du planificateur", "implementer": "de l'implémenteur",
           "reviewer": "du relecteur", "prover": "du prouveur", "designer": "du designer"}


def _step_box(phase: str | None, stage: str) -> str:
    if phase is None:
        return "Cadrage" if stage in _FRAMING else _STEP_KEPT
    plain = "".join(c for c in normalize("NFD", phase.strip().lower()) if not 0x300 <= ord(c) < 0x370)
    return next((box for key, box in _STEP_BOX if plain.startswith(key)), _STEP_KEPT)


@dataclass(frozen=True)
class DagRun:
    n: int
    id: str
    started_at: str
    ended_at: str | None = None
    status: str = ""
    cost_usd: float | None = None


@dataclass(frozen=True)
class DagNode:
    id: str
    lane: str
    kind: str                     # director | orchestrator | agent | land | land-refused
    label: str
    at: str
    title: str
    caption: str = ""
    ended_at: str | None = None
    run: int | None = None
    digest: bool = False
    step: str | None = None       # the console's step the card reaches at this node
    phase: str | None = None
    brief: str | None = None
    returned: str | None = None
    kept: str | None = None
    note: str | None = None
    command: str | None = None
    model: str | None = None
    tools: tuple = ()             # ((name, count), ...)
    calls: int | None = None
    transcript: str | None = None
    wait_from: str | None = None  # the id of the node the Director's answer waited for
    running: bool = False
    agent_id: str | None = None   # agent nodes: the sub-agent's id
    cost_usd: float | None = None  # agent nodes: its estimated cost, already inside the runs' total (never added to it)
    tokens: tuple = ()            # ((in, n), (out, n), (cacheRead, n), (cacheWrite, n)) when its usage is known
    cost_partial: bool = False    # the sub-agent's file was read in part: the cost is a lower bound
    artifacts: tuple = ()         # agent nodes: the paths it wrote or edited
    artifacts_partial: bool = False  # its file was read in part and it wrote some: the list may be incomplete


@dataclass(frozen=True)
class DagEdge:
    source: str
    target: str
    kind: str                     # dispatch | return | human | flow


@dataclass(frozen=True)
class DagStats:
    duration_s: float = 0
    agents: int = 0
    agent_s: float = 0
    wait_s: float = 0
    runs: int = 0
    tools: int = 0
    cost_usd: float | None = None


@dataclass(frozen=True)
class Dag:
    runs: tuple = ()
    nodes: tuple = ()
    edges: tuple = ()
    stats: DagStats = field(default_factory=DagStats)
    live: bool = False
    partial: bool = False


@dataclass
class _Ev:
    dt: datetime
    tier: int                     # at the same instant: the journal, a run's start, an agent, its digest, bin/land
    idx: int
    kind: str
    data: object


def edge_kind(a: str, b: str) -> str:
    """The kind of an edge between a node of lane `a` and one of lane `b`."""
    if a == b:
        return "flow"
    if "director" in (a, b):
        return "human"
    if a == "orchestrator" and b in _AGENT_SET:
        return "dispatch"
    if a in _AGENT_SET and b == "orchestrator":
        return "return"
    return "flow"


def _t(s) -> datetime | None:
    return moment.parse(s) if s else None


def _money(usd: float, approx: bool) -> str:
    return f"{'≈' if approx else ''}{usd:.2f}".replace(".", ",") + " $"


def _agent_caption(calls: int, duration: str | None, cost: str | None) -> str:
    """« 3 appels · 41 min · 0,42 $ »; the duration goes first when that overflows CAPTION_MAX (the node's width)."""
    full = " · ".join(p for p in (f"{calls} appels", duration, cost) if p)
    return full if len(full) <= CAPTION_MAX else _cut(" · ".join(p for p in (f"{calls} appels", cost) if p), CAPTION_MAX)


def _cut(s: str, n: int) -> str:
    s = s or ""
    return s if len(s) <= n else s[: n - 1] + "…"


def _dur(seconds: float) -> str:
    m = int(round(seconds / 60))
    return f"{m} min" if m < 60 else f"{m // 60} h {m % 60:02d}"


def _num(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def build(card_id: str, runs: Sequence[Mapping], steps: Sequence[Step], subagents: Sequence[Subagent],
          entries: Sequence[Mapping], lands: Sequence[Mapping]) -> Dag:
    """The card's DAG. `runs`: the records of the role card-<id> (id, status, started_at, ended_at, cost_usd, model, session);
    `steps`: the steps of the last run's transcript; `subagents`: its native subagents; `entries`: the card's journal;
    `lands`: the land.* events of improve-<id>."""
    rs = sorted((r for r in runs if _t(r.get("started_at"))), key=lambda r: _t(r["started_at"]))
    starts = [_t(r["started_at"]) for r in rs]

    def run_of(dt: datetime) -> int | None:
        n = None
        for i, s in enumerate(starts, 1):
            if s <= dt:
                n = i
        return n

    subs = {s.tool_use_id: s for s in subagents if s.tool_use_id}
    evs: list[_Ev] = []
    armed_at = None
    for i, e in enumerate(entries):
        if not isinstance(e, Mapping) or card_log.entry_faults(dict(e)) or e["kind"] == "say":
            continue
        dt = _t(e["at"])
        if e["kind"] == "armed":
            if e["mode"] != "orchestrated":
                continue
            armed_at = dt
        evs.append(_Ev(dt, 0, i, "journal", e))
    for i, r in enumerate(rs):
        evs.append(_Ev(starts[i], 1, i, "run", (i + 1, r)))
    called = set()
    for i, st in enumerate(steps):
        if st.kind == "tool" and st.ref and st.ref not in called:
            called.add(st.ref)
            sub = subs.get(st.ref)
            dt = _t(sub.started_at if sub else None) or _t(st.at) or (starts[-1] if starts else None)
            if dt:
                evs.append(_Ev(dt, 2, i, "agent", (st, sub)))
                if sub and _t(sub.ended_at):
                    evs.append(_Ev(_t(sub.ended_at), 3, i, "digest", sub))
    for i, s in enumerate(subagents):
        if s.tool_use_id in called or s.spawn_depth > 1 or not _t(s.started_at):
            continue
        evs.append(_Ev(_t(s.started_at), 2, 10_000 + i, "agent", (None, s)))
        if _t(s.ended_at):
            evs.append(_Ev(_t(s.ended_at), 3, 10_000 + i, "digest", s))
    for i, e in enumerate(lands):
        dt = _t(e.get("ts"))
        if dt and (armed_at is None or dt >= armed_at) and isinstance(e.get("kind"), str):
            evs.append(_Ev(dt, 4, i, "land", e))
    evs.sort(key=lambda v: (v.dt, v.tier, v.idx))

    says = sorted(((_t(s.at), s.text) for s in steps if s.kind == "say" and _t(s.at)), key=lambda x: x[0])
    prompts: dict[int, str] = {}
    for s in steps:
        dt = _t(s.at)
        n = run_of(dt) if dt else None
        if s.kind == "prompt" and n and n not in prompts:
            prompts[n] = _cut(s.text, NOTE_MAX)

    nodes: list[DagNode] = []
    edges: list[DagEdge] = []
    waits: list[tuple[datetime, datetime]] = []
    state = {"stage": "", "phase": None, "step_name": None, "last": None, "n": 0}
    open_waits: list[tuple[str, str, str, bool]] = []   # (node id, kind, ask id, validate)
    agents: dict[int, DagNode] = {}   # the agent nodes, by the index of their event

    def add(node: DagNode, dt: datetime, spine: bool = True) -> DagNode:
        state["n"] += 1
        node = replace(node, id=f"n{state['n']}", phase=state["phase"])
        state["phase"] = None
        nodes.append(node)
        if spine:
            if state["last"]:
                edges.append(DagEdge(state["last"].id, node.id, edge_kind(state["last"].lane, node.lane)))
            state["last"] = node
        return node

    def step_of(new: str | None) -> str | None:
        if new:
            state["stage"] = new
        return new

    for v in evs:
        at = moment.z(v.dt)
        if v.kind == "journal":
            e = v.data
            k = e["kind"]
            run = run_of(v.dt) if e["from"] == "orchestrator" else None
            cmd = f"bin/guildery card {card_id}"
            if k == "phase":
                state["phase"] = state["step_name"] = e["label"]   # `phase` is the next node's, `step_name` lasts
            elif k == "armed":
                add(DagNode("", "director", "director", "Armée", at, "Le Directeur arme la carte", caption="carte déposée",
                            step=step_of("framing"), note=e["idea"]), v.dt)
            elif k == "frame":
                n = len(e["questions"])
                node = add(DagNode("", "orchestrator", "orchestrator", "Frame", at, f"Dépose le cadrage : {e['title']}",
                                   caption=f"{n} question{'s' if n > 1 else ''}" if n else "demande le Go", run=run,
                                   step=step_of("awaiting-verdict"), command=f"{cmd} frame --file {e['file']}"), v.dt)
                open_waits.append((node.id, "frame", "", False))
            elif k == "ask":
                val = e["validate"]
                node = add(DagNode("", "orchestrator", "orchestrator", "? Valider" if val else "? Question", at, e["text"],
                                   caption=_cut(e["text"], CAPTION_MAX), run=run, step=step_of("validation") if val else None,
                                   command=f"{cmd} ask {'--validate ' if val else ''}{e['id']}"), v.dt)
                open_waits.append((node.id, "ask", e["id"], val))
            elif k == "proof":
                add(DagNode("", "orchestrator", "orchestrator", "Preuve", at, e.get("caption") or e["file"].rsplit("/", 1)[-1],
                            caption=_cut(e.get("caption") or "", CAPTION_MAX), run=run, command=f"{cmd} proof {e['file']}"), v.dt)
            elif k == "build":
                add(DagNode("", "orchestrator", "orchestrator", "Build", at, f"Crée le worktree {e['worktree']}", run=run,
                            step=step_of("building"), command=f"{cmd} build"), v.dt)
            elif k == "ready":
                add(DagNode("", "orchestrator", "orchestrator", "Ready", at, "Annonce le changement prêt", run=run,
                            step=step_of("landing"), command=f"{cmd} ready"), v.dt)
            elif k == "blocked":
                add(DagNode("", "orchestrator", "orchestrator", "Bloquée", at, e["why"], run=run, note=e["why"],
                            command=f"{cmd} blocked"), v.dt)
            elif k == "answer":
                verdict, q = e.get("verdict"), e.get("question")
                if verdict:
                    label, new = _VERDICT[verdict]
                elif q:
                    label, new = "Réponse", "framing" if state["stage"] in ("", "framing", "awaiting-verdict") else None
                else:
                    label, new = "Message", None
                cap = (f"{q} : {e['option']}" if q and e.get("option") else q) if q else ""
                wait = None
                if verdict or q:
                    if open_waits:
                        wait = open_waits[-1][0]
                    if q:
                        open_waits[:] = [w for w in open_waits if w[2] != q]
                    elif verdict in ("validate", "refuse"):
                        open_waits[:] = [w for w in open_waits if not w[3]]
                    else:
                        open_waits[:] = [w for w in open_waits if w[1] != "frame"]
                if wait:
                    src = next(n for n in nodes if n.id == wait)
                    waits.append((_t(src.at), v.dt))
                add(DagNode("", "director", "director", label, at, f"{label} du Directeur", caption=_cut(cap or e.get("text") or "", CAPTION_MAX),
                            step=step_of(new), note=e.get("text") or None, wait_from=wait), v.dt)
        elif v.kind == "run":
            n, r = v.data
            first = n == 1
            new = "building" if state["stage"] == "go-sent" else None
            add(DagNode("", "orchestrator", "orchestrator", "Lit idée" if first else "↺ Reprise", at,
                        "L'orchestrateur lit l'idée" if first else "Reprise de la session", caption=f"run {n}",
                        ended_at=moment.z_of(r.get("ended_at")), run=n, step=step_of(new), model=r.get("model") or None,
                        note=prompts.get(n),
                        command=f"claude -p {'--session-id' if first else '--resume'} {r.get('session') or r.get('id') or ''}".strip()), v.dt)
        elif v.kind == "agent":
            st, sub = v.data
            lane = AGENT_LANES.get(sub.agent_type, "other") if sub else "other"
            label = (sub.agent_type[5:] if sub and sub.agent_type.startswith("card-") else sub.agent_type) if sub and sub.agent_type else "agent"
            calls = sum(c for _, c in sub.tools) if sub else None
            usage = sub.usage if sub and isinstance(sub.usage, dict) else None
            cost = usage.get("costUsd") if usage and _num(usage.get("costUsd")) else None
            cap = ""
            if sub:
                long = sub.duration_s is not None and sub.duration_s >= LONG_AGENT_S
                cap = _agent_caption(calls, _dur(sub.duration_s) if long else None,
                                     _money(cost, sub.partial) if cost is not None else None)
            said = [x.text for x in sub.steps if x.kind == "say"] if sub else []
            run = run_of(v.dt)
            node = DagNode("", lane, "agent", label, at, (sub.description if sub and sub.description else (st.text if st else label)),
                           caption=cap, ended_at=moment.z_of(sub.ended_at) if sub else None, run=run,
                           brief=(sub.brief or sub.prompt or None) if sub else None,
                           returned=(sub.reply or (said[-1] if said else None) or None) if sub else None, model=sub.model or None if sub else None,
                           tools=tuple(sub.tools) if sub else (), calls=calls,
                           transcript=f"subagents/agent-{sub.agent_id}.jsonl" if sub else None,
                           running=bool(sub and sub.finished is False), agent_id=sub.agent_id if sub else None, cost_usd=cost,
                           tokens=tuple((k, usage.get(k) or 0) for k in ("in", "out", "cacheRead", "cacheWrite")) if usage else (),
                           cost_partial=bool(sub and sub.partial and cost is not None),
                           artifacts=tuple(sub.files) if sub else (), artifacts_partial=bool(sub and sub.partial and sub.files))
            added = agents[v.idx] = add(node, v.dt, spine=False)
            if state["last"]:
                edges.append(DagEdge(state["last"].id, added.id, edge_kind(state["last"].lane, lane)))
        elif v.kind == "digest":
            agent = agents.get(v.idx)
            if agent is None:
                continue
            kept = next((txt for dt, txt in says if dt >= v.dt and run_of(dt) == agent.run), None)
            node = add(DagNode("", "orchestrator", "orchestrator", _step_box(state["step_name"], state["stage"]), at, f"Retenu du retour {_SOURCE.get(agent.label, 'de ' + agent.label)}",
                               caption=_cut(kept or "", CAPTION_MAX), run=agent.run, digest=True, kept=kept), v.dt)
            edges.append(DagEdge(agent.id, node.id, "return"))
        elif v.kind == "land":
            e = v.data
            ok = e["kind"] == "land.ok" or (e["kind"] == "land.approved" and e.get("landed") is True)
            reason = str(e.get("reason") or "")
            code = _LAND_CODE.get(reason)
            if ok:
                add(DagNode("", "land", "land", "land ✓", at, "bin/land réussi", caption="main avance", step=step_of("delivered"),
                            command="land.ok", note=str(e.get("detail") or "") or None), v.dt)
            else:
                add(DagNode("", "land", "land-refused", f"land ✗ {code}" if code else "land ✗", at,
                            "bin/land retenu" if e["kind"] == "land.held" else "bin/land refusé",
                            caption=f"code {code}" if code else _cut(reason, CAPTION_MAX), command=f"{e['kind']} {reason}".strip(),
                            note=_cut(str(e.get("detail") or ""), NOTE_MAX) or None), v.dt)
    return _finish(rs, nodes, edges, waits, any(s.partial for s in subagents))


def _finish(rs: list, nodes: list[DagNode], edges: list[DagEdge], waits: list[tuple[datetime, datetime]], sub_partial: bool) -> Dag:
    runs = tuple(DagRun(n, str(r.get("id") or ""), moment.z_of(r["started_at"]) or "", moment.z_of(r.get("ended_at")), str(r.get("status") or ""),
                        r["cost_usd"] if _num(r.get("cost_usd")) else None) for n, r in enumerate(rs, 1))
    live = next((r for r in reversed(runs) if r.status == "running"), None)
    if live and not any(n.running for n in nodes):   # the run's last node is where the session is
        last = next((i for i in range(len(nodes) - 1, -1, -1) if nodes[i].run == live.n), None)
        if last is not None:
            nodes[last] = replace(nodes[last], running=True)
    partial = len(nodes) > NODES_MAX
    if partial:
        nodes = nodes[-NODES_MAX:]
        kept = {n.id for n in nodes}
        edges = [e for e in edges if e.source in kept and e.target in kept]
        nodes = [replace(n, wait_from=n.wait_from if n.wait_from in kept else None) for n in nodes]
    agents = [n for n in nodes if n.kind == "agent"]
    spans = []
    for n in nodes:
        a = _t(n.at)
        spans += [d for d in (a, _t(n.ended_at)) if d]
    merged: list[list[datetime]] = []
    for a, b in sorted(waits):
        if merged and a <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], b)
        else:
            merged.append([a, b])
    costs = [r.cost_usd for r in runs if r.cost_usd is not None]
    stats = DagStats(
        duration_s=(max(spans) - min(spans)).total_seconds() if spans else 0, agents=len(agents),
        agent_s=sum((_t(n.ended_at) - _t(n.at)).total_seconds() for n in agents if n.ended_at),
        wait_s=sum((b - a).total_seconds() for a, b in merged), runs=len(runs),
        tools=sum(n.calls or 0 for n in agents), cost_usd=sum(costs) if costs else None)
    return Dag(runs, tuple(nodes), tuple(edges), stats, live is not None, partial or sub_partial)
