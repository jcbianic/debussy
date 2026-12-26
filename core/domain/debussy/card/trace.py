"""trace: `CardTrace`, what a card shows of the work done on it, what `Cards.trace` is: who worked on it and what each did there, the time it
took, what it cost. The rules are the pure files' (`timeline.py`, `relations.py`, `delegations.py`, `journal.py`); here is what they are
given: the card and its journal, read under the ledger's lock, the sessions and the assignments that worked for it, read with the lock released.

    timeline(key)              its journal told as time: a phase per state it went through, its time in five parts (work, the execution of its jobs, their
                               wait in line, the Director's wait, the system), what happened in each; from the ledger alone
    cost(key)                  what it cost and how that splits: by who worked, by model and family, by phase; each adding up to its total; from the ledger alone
    relations(key)             who worked on it, with whom, and what they said, word for word; from the ledger alone
    instruments(key, party)    what a party used on it: tools, skills and connectors, read from the traces of its sessions, on demand, never polled
    delegations(key)           the delegations of it that its conversation shows now, each with its last step; polled
    tree(key)                  its handler's family, the sessions of its delegations drawn under the session that gave each; from the ledger alone"""

from __future__ import annotations

import builtins
from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import replace
from typing import Any, Literal

from debussy.agent import Assignments
from debussy.artifact import versions
from debussy.card import delegations as dg
from debussy.card import journal as j
from debussy.card import model as d
from debussy.card import relations as rel
from debussy.card import timeline as tl
from debussy.card.homes import Homes
from debussy.card.journal import Words
from debussy.card.model import MAX_DELEGATION_DEPTH, CardEntry
from debussy.card.reading import Reading, _Reach
from debussy.card.store import CardStore
from debussy.card.views import (
    CardCost,
    CardDelegation,
    CardDelegations,
    CardInstruments,
    CardRelations,
    CostFamily,
    CostModel,
    CostPart,
    CostPhase,
    DelegationStep,
    Timeline,
)
from debussy.kernel.errors import DomainError, not_found
from debussy.session import Sessions, SessionView, Tree


class CardTrace:
    def __init__(
        self,
        store: CardStore,
        lock: Any,
        reading: Reading,
        sessions: Sessions,
        agents: Assignments,
        homes: Homes,
        *,
        post_of: Callable[[str], str | None],
        clock: Callable[[], str],
    ):
        """The objects `Cards` holds, and the callables it is given: `post_of`, the post a steward holds by the thread it was born with (Board's
        rule), which says who of the board worked on the card."""
        self._store, self._lock, self._reading = store, lock, reading
        self._sessions, self._agents, self._homes = sessions, agents, homes
        self._post_of, self._clock = post_of, clock

    def timeline(self, key: str) -> Timeline:
        """The card's journal told as time: its lines; the runs of the sessions it owns (its assignments' and those given it by hand),
        of the delegations below its handler and of their sub-sessions (`Sessions.tree`); and, replayed line after line, the
        decisions only the Director takes that its board then says it awaits. Its end is now, or when it was archived. From the ledger
        alone: no file, no process."""
        with self._lock:
            c = self._reading.need(key)
        return self._told(c, self._reading.reach(c.id).sessions)

    def cost(self, key: str) -> CardCost:
        """What the card cost and how it splits (`CardCost`): by who worked (its handler, the delegations below it one line per
        agent delegated to, the sessions given it by hand; the stewards of its board and states are not imputed to it), by model (what a
        run says each model served, else the model asked for, estimated; and by family), and by phase of its timeline (read there, not
        computed again). A parent card has a part more, its sub-cards. Parts, models and families add up to the total; the phases are its
        own work, its sub-cards' not among them. From the ledger alone: no file, no process."""
        with self._lock:
            c = self._reading.need(key)
            kids = self._store.sub_cards(c.id)
        reach = self._reading.reach(c.id)
        below = [self._reading.reach(k) for k in kids]  # a parent card costs its sub-cards' work too, one level (ADR 0069)
        parts = d.interveners(reach.spends, [sum(s.cost for s in r.spends) for r in below])
        by = self._sessions.by_model([*reach.owners, *(o for r in below for o in r.owners)])
        return CardCost(
            card=c.id,
            total_usd=round(sum(p.cost for p in parts), 6),
            parts=[CostPart(part=p.part, agent=p.agent, count=p.count, cost_usd=p.cost) for p in parts],
            models=[CostModel.model_validate(m) for m in by.models],
            families=[CostFamily.model_validate(f) for f in by.families],
            phases=[CostPhase(state=p.state, label=p.label, cost_usd=p.cost_usd) for p in self._told(c, reach.sessions).phases],
        )

    def relations(self, key: str) -> CardRelations:
        """Who worked on the card, with whom, and what they said (`CardRelations`): the Director, its handler, the delegations in
        the order of their first exchange, the stewards of its board that wrote to them or were written to (named by their persona, their
        runs, states and cost those of their work on this card), and any other that wrote to them; each exchange word for word
        (the messages its sessions received, the lines of its journal its sessions signed, which go to the Director). From the ledger
        alone: no file, no process, nothing read of a session's trace."""
        with self._lock:
            c = self._reading.need(key)
            journal, held = self._reading.journal(c.id)
        members, stewards, ignored, words = self._parties(c, self._reading.reach(c.id))
        found = versions(held.values(), j.seals(journal, words))
        number = {a.place: n for vs in found.values() for n, v in enumerate(vs, 1) for a in v.artifacts}
        lines = [
            rel.Line(e.id or 0, e.at, e.actor.ref, e.kind, e.text, words.kinds.get(e.kind, ""))
            if e.kind != "artifact"
            else rel.Line(
                e.id or 0,
                e.at,
                e.actor.ref,
                e.kind,
                e.text,
                j.type_label(words.artifacts, e.data["type"]),
                e.data["type"],
                number.get(e.id or 0, 1),
            )
            for e in journal
            if e.actor.kind == "session"
        ]
        kin = self._homes.kin(c, {x.to for m in members for x in m.sent})
        return rel.relations(
            c.id, c.created_at, c.archived_at or self._clock(), c.archived_at is None, members, lines, ignored, stewards, kin
        )

    def instruments(self, key: str, party: str = "") -> CardInstruments:
        """What a party used on the card (`CardInstruments`): the tools (`Bash` by command), the skills and the connectors of its
        sessions, added up. `party` is the key of an assignment of the card (`assignment:<id>`) or its name, that of any mission of the
        party it belongs to (ADR 0089), which answers under the key and the name of its oldest; empty, its handler's party. When it names
        no mission, it is looked for among the stewards of the board that exchanged with the card (`_parties`): by key, by the key of one of
        its reliefs or by name; a steward answers under the key and the name of its oldest relief, with what it did on the card alone
        (D10 of card 209): the trace of its card runs that are not shared (`rel.steward_runs`), read on those runs only, and `board_runs`
        counts the shared ones, not read; its servers are said of the board (`servers_of_board`). Another is NOT_FOUND `PARTY`. Dearer
        than `relations` (it reads the trace of each session, with the lock released): the console asks it on demand, never in a loop.
        A trace that does not read leaves `readable` false and the rest is given."""
        with self._lock:
            c = self._reading.need(key)
        reach = self._reading.reach(c.id)
        members = self._missions(reach)
        who = rel.party_of(members)
        named = {a.key: a.name for _, a, _ in reach.assigned}
        mine = next((m for m in members if (party and party in (m.key, m.name, named.get(m.key))) or (not party and m.depth == 0)), None)
        if mine is None and party:
            return self._steward_instruments(c, reach, party)
        if mine is None:
            raise not_found("PARTY", f"carte {c.id} : pas de handler")
        theirs = [m for m in members if who[m.key] == who[mine.key]]
        used = [self._used(sid) for m in theirs for sid in m.sessions]
        return rel.instruments(c.id, theirs[0].key, named.get(theirs[0].key, theirs[0].name), used)

    def delegations(self, key: str) -> CardDelegations:
        """The delegations of the card that are shown now (`CardDelegations`, the rule is `dg.presence`): those at work and those
        that gave back and whose owner has not read it, in the order they were given, each one right after
        the one that gave it, and whom each waits for. One read of the states of their sessions and of their owners', then one stream read
        of each delegation shown (the last step of those at work): it is not the ledger alone."""
        with self._lock:
            c = self._reading.need(key)
        reach = self._reading.reach(c.id)
        held = {a.key: mine for _, a, mine in reach.assigned}
        states = self._sessions.states([s.id for _, _, mine in reach.assigned for s in mine])
        names, lines = {}, []
        personas = {}
        for _, a, _ in reach.assigned:
            try:
                found = self._agents.persona(a.key)
            except DomainError:
                found = None
            personas[a.key] = found
            names[a.key] = found.name if found else a.label
        for depth, a, mine in sorted(reach.assigned, key=lambda x: (x[1].born_at, x[1].id)):
            if not depth or not mine:
                continue
            last = states[max(mine, key=lambda s: (s.started_at, s.id)).id]
            owner = [states[s.id].run_started_at for s in held.get(a.owner, ())]
            state = dg.presence(last.status, last.live, last.run_started_at, last.run_ended_at, owner)
            if not state:
                continue
            got = self._sessions.get(last.id, steps=1 if state == "running" else 0)
            run = max(got.runs, key=lambda r: r.n)
            told = next((m for m in got.messages if m.run == run.id and not m.sender.startswith("engine")), None)
            told = told or next(
                (m for m in got.messages if not m.sender.startswith("engine")), None
            )  # a resumed run was told the engine's note: the brief stays
            ask = (told.text or told.preamble) if told else ""
            cuts: list[Literal["quota", "sleep", ""]] = [r.cut for r in sorted(got.runs, key=lambda r: r.n)]
            resumed: Literal["quota", "sleep", ""] = next((c for c in cuts[-2:][::-1] if c), "") if state == "running" else ""
            persona = personas[a.key]
            lines.append(
                CardDelegation(
                    key=a.key, name=a.label, agent=a.role, persona=persona.name if persona else "", title=got.session.title,
                    has_face=persona.has_face if persona else False, depth=depth, by=a.owner, by_name=names.get(a.owner, a.owner_name),
                    session=last.id, run=run.n, state=state, since=run.started_at, ended_at=run.ended_at, cost_usd=run.cost_usd or 0.0,
                    ask=ask, said=last.said, failure=last.failure, resumed=resumed,
                    step=DelegationStep(kind=got.steps[-1].kind, line=got.steps[-1].line, at=got.steps[-1].at) if got.steps else None,
                )
            )  # fmt: skip
        lines = dg.in_tree_order(lines, lambda x: x.key, lambda x: x.by)
        for x in lines:
            x.waits = dg.waits_for(x.state, [(names[y.key], y.state) for y in lines if y.by == x.key])
        return CardDelegations(card=c.id, delegations=lines)

    def tree(self, key: str) -> Tree:
        """The card's tree: its handler's family, with the sessions of its delegations drawn under the current session of the
        assignment that owns each (a delegation is owned by an assignment, in no session's tree). A read of the ledger alone."""
        with self._lock:
            c = self._reading.need(key)
        owner = f"card:{c.id}"
        reach = self._agents.chains.reach([owner], MAX_DELEGATION_DEPTH)[owner]
        handler = reach.current()
        if handler is None:
            raise not_found("NO_HANDLER", f"carte {c.id} : la carte n'a pas de handler")
        current = {a.key: a.current.id for a in reach.assignments if a.current is not None}
        under = {s.id: current[a.parent] for a in reach.assignments if a.depth and a.parent in current for s in a.sessions}
        return self._sessions.tree(handler.id, under=under)

    def _told(self, c: CardEntry, owned: Sequence[SessionView]) -> Timeline:
        """The card's timeline, told from the sessions that work for it."""
        with self._lock:
            journal, held = self._reading.journal(c.id)
        nodes, jobs = self._reading.work(owned)
        labels = self._sessions.names([x.id for x in nodes])
        runs = self._reading.runs(nodes, labels)
        cycles = self._reading.cycles(c)
        t = tl.timeline(
            journal,
            runs,
            self._reading.awaits(c, journal, held, cycles),
            jobs=jobs,
            end=c.archived_at or self._clock(),
            live=c.archived_at is None,
            outcome=cycles.cards.outcome if cycles else lambda _: "",
        )
        words = self._reading.vocabulary([c], {c.board: cycles} if cycles else {}).get((c.board, c.type), Words())
        return Timeline.of(c.id, t, words.states, words.kinds, self._reading.names(e.actor for e in journal))

    def _parties(
        self, c: CardEntry, reach: _Reach
    ) -> tuple[builtins.list[rel.Member], builtins.list[rel.Member], builtins.set[str], Words]:
        """What `relations` and `instruments` read of the parties: the card's missions with their runs, messages and persona, the stewards
        of its board that exchanged with them (`_stewards`), the sessions given by hand (`ignored`: no party's) and the board's words."""
        cycles = self._reading.cycles(c)
        words = self._reading.vocabulary([c], {c.board: cycles} if cycles else {}).get((c.board, c.type), Words())
        missions = self._missions(reach)
        ignored = {s.id for s in reach.direct} | self._reading.below(reach).keys()
        ours = ignored | {x for m in missions for x in m.sessions}
        told: dict[str, builtins.list[rel.Sent]] = {}
        heard: dict[str, builtins.list[rel.Said]] = {}
        for m in missions:
            told[m.key] = [rel.Sent(x.id, x.at, x.to, x.to_name, x.text, x.preamble) for x in self._sessions.sent(list(m.sessions))]
        members = []
        for m in missions:
            runs, received = [], []
            for sid in m.sessions:
                got = self._sessions.get(sid)
                runs += [rel.Run(r.id, sid, r.n, r.status, r.started_at, r.ended_at, r.cost_usd) for r in got.runs]
                received += [
                    rel.Said(x.id, x.at, x.sender, x.sender_name, sid, x.text, x.preamble, x.run) for x in got.messages if x.id is not None
                ]
            heard[m.key] = received
            try:
                p = self._agents.persona(m.key)
            except DomainError:
                p = None
            persona, face = (p.name, p.has_face) if p else ("", False)
            members.append(replace(m, persona=persona, has_face=face, runs=runs, received=received))
        stewards = self._stewards(c, words, {x.to for ms in told.values() for x in ms}, heard)
        steward_sessions = {sid for m in stewards for sid in m.sessions}
        members = [replace(m, sent=[x for x in told[m.key] if x.to not in ours and x.to not in steward_sessions]) for m in members]
        return members, stewards, ignored, words

    def _stewards(
        self,
        c: CardEntry,
        words: Words,
        told: builtins.set[str],
        heard: Mapping[str, builtins.list[rel.Said]],
    ) -> builtins.list[rel.Member]:
        """The stewards of the card's board (a stage's, a task's, the archivist: an assignment of the board whose thread has a post) that
        exchanged with a session of the card: it wrote to one (`heard`: what the missions received) or was written to (`told`: the sessions
        they sent to). Only the sessions that did are read, `sent` once per session. What they received and sent is cut to the card's window
        (its birth to its end) for what is shown; the whole goes in `whole_*`, which decides whether a run is shared. The Board Steward and the recruits (no post) are no steward here.
        A card without a board has none."""
        if not c.board:
            return []
        owned = self._agents.owned_by([f"board:{c.board}"])[f"board:{c.board}"]
        posts = {a.key: (a, post) for a in owned.assignments if (post := self._post_of(a.thread)) is not None}
        spoke = {x.sender for rs in heard.values() for x in rs} | told
        sessions = [s for s in owned.sessions if s.owner in posts and s.id in spoke]
        if not sessions:
            return []
        start, end = c.created_at, c.archived_at or self._clock()
        found = []
        for key in dict.fromkeys(s.owner for s in sessions):
            a, post = posts[key]
            mine = [s for s in sessions if s.owner == key]
            runs, received, sent = [], [], []
            for s in mine:
                got = self._sessions.get(s.id)
                runs += [rel.Run(r.id, s.id, r.n, r.status, r.started_at, r.ended_at, r.cost_usd) for r in got.runs]
                received += [
                    rel.Said(x.id, x.at, x.sender, x.sender_name, s.id, x.text, x.preamble, x.run) for x in got.messages if x.id is not None
                ]
                sent += [rel.Sent(x.id, x.at, x.to, x.to_name, x.text, x.preamble, s.id) for x in self._sessions.sent([s.id])]
            try:
                p = self._agents.persona(key)
            except DomainError:
                p = None
            state = post.removeprefix("stage:") if post != "watch" else ""
            found.append(
                rel.Member(
                    key,
                    a.role_name or a.role,
                    a.owner,
                    a.owner_name,
                    0,
                    agent=a.role,
                    persona=p.name if p else "",
                    has_face=p.has_face if p else False,
                    archived=a.archived,
                    sessions=[s.id for s in mine],
                    runs=runs,
                    received=[x for x in received if start <= x.at <= end],
                    sent=[y for y in sent if start <= y.at <= end],
                    whole_received=received,
                    whole_sent=sent,
                    born_at=a.born_at,
                    post=post,
                    post_name=words.states.get(state, state) if state else "",
                )
            )
        return found

    def _missions(self, reach: _Reach) -> builtins.list[rel.Member]:
        """The missions of a card: its assignments, at any depth (ADR 0089), nothing else. `cost_usd` is the whole of its sessions'
        trees, a sub-session given by hand below one included (`Reading.below`). Sorted by (depth, birth, key); no run, no message, no persona
        yet (`relations` completes them). Read apart from `Reading.reach`, which the hot paths read."""
        found = [
            rel.Member(
                a.key, a.label, a.owner, a.owner_name, depth, agent=a.role, archived=a.archived,
                sessions=[s.id for s in mine], cost_usd=round(sum(s.tree_cost_usd for s in mine), 6),
                title=max(mine, key=lambda s: (s.started_at, s.id)).title if mine else "", born_at=a.born_at,
            )
            for depth, a, mine in reach.assigned
        ]  # fmt: skip
        names = {m.key: m.name for m in found}
        found = [replace(m, owner_name=names.get(m.owner, m.owner_name)) for m in found]
        return sorted(found, key=lambda m: (m.depth, m.born_at, m.key))

    def _steward_instruments(self, c: CardEntry, reach: _Reach, party: str) -> CardInstruments:
        """The instruments of the steward `party` names (see `instruments`): the reliefs of its post and its agent make one party, under
        the key and the name of the oldest. NOT_FOUND `PARTY` when none of the stewards of the card has that key or name."""
        missions, stewards, ignored, _ = self._parties(c, reach)
        found = next((m for m in stewards if party in (m.key, m.name)), None)
        if found is None:
            raise not_found("PARTY", f"carte {c.id} : pas de partie {party!r}")
        theirs = sorted((m for m in stewards if (m.post, m.agent) == (found.post, found.agent)), key=lambda m: (m.born_at, m.key))
        card = ignored | {sid for m in missions for sid in m.sessions}
        used, shared = [], 0
        for m in theirs:
            mine = rel.steward_runs(m, card)
            shared += sum(1 for on in mine.values() if on)
            for sid in m.sessions:
                used.append(self._used(sid, [r for r, on in mine.items() if not on]))
        return rel.instruments(c.id, theirs[0].key, theirs[0].name, used, board_runs=shared, servers_of_board=True)

    def _used(self, sid: str, runs: Collection[str] | None = None) -> rel.Used:
        """What the session `sid` did, from its trace (read on `runs` alone when given): its calls, skills and servers."""
        starts = {r.n: r.started_at for r in self._sessions.get(sid).runs}
        try:
            t = self._sessions.trace(sid, runs)
        except DomainError, OSError:
            return rel.Used(sid, readable=False)
        return rel.Used(
            sid,
            calls=[
                rel.Call(
                    step.tool.at or starts.get(r.n, ""),
                    sid,
                    r.n,
                    step.tool.name,
                    step.tool.arg,
                    step.tool.ok,
                    step.tool.server,
                    step.tool.server_tool,
                    bool(step.tool.at),
                )
                for r in t.runs
                for step in r.steps
                if step.tool
            ],
            skills=[(k.name, k.count, [starts[n] for n in k.runs if n in starts]) for k in t.skills],
            servers=[(x.name, x.status) for x in t.connectors],
            servers_read=t.servers_read,
            at=max(starts.values(), default=""),
        )
