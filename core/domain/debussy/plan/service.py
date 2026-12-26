"""service: `Plan`, the deep module of the Plan brick: what the Director means to do before a card is born.

  read(cut)                    the plan at a cut: its columns, one tile per intake still alive, and the intakes still raw. The ledger alone
  create(NewIdea, caller)      an idea typed in: a raw intake, no card
  set(key, change, caller)     one decision (`model.PlanChange`), kept whole or refused; it answers `Changed`, whose `before` undoes it
                               (a delivery is the Director's alone and is not undone)

A decision is read and written in one transaction, under the ledger's lock. Nothing here makes a card."""

from __future__ import annotations

import threading
from collections.abc import Callable, Iterable, Sequence
from dataclasses import replace
from pathlib import Path
from typing import overload

from debussy.agent import Assignments, Birth, Conversation
from debussy.board import Boards, Talks
from debussy.card import Arm, Cards, CardView, NewCard
from debussy.kernel.caller import DIRECTOR, Caller, director, is_director
from debussy.kernel.caller import key as caller_key
from debussy.kernel.clock import instant, now
from debussy.kernel.director import Login
from debussy.kernel.errors import DomainError, invalid, not_found, refused
from debussy.kernel.sqlite import Ledger
from debussy.kernel.text import TITLE_MAX, checked_title, clipped_title
from debussy.plan import cut as c
from debussy.plan import definition, files, graph, progress, prompts
from debussy.plan import model as m
from debussy.plan.store import PlanStore
from debussy.plan.views import (
    BlockerView,
    Changed,
    ColumnView,
    FeatureView,
    IntakeProgress,
    IntakeView,
    NewFeature,
    NewIdea,
    NewRelease,
    PlanAddressee,
    PlanArming,
    PlanCounts,
    PlanIssue,
    PlanIssues,
    PlanRecruit,
    PlanView,
    ReleaseView,
    RowView,
    TakeIssue,
    TileView,
)
from debussy.runners import HUB, Runners
from debussy.session import Attachment, Told

THREAD = "Planification"  # what the plan's owner is called: French in the domain, as `board.THREADS`
OWNER = "plan:plan"  # the owner of the plan's conversations (`agent.parse_owner` accepts `plan:`): one plan, so one name


class Plan:
    def __init__(
        self,
        ledger: Ledger,
        *,
        clock: Callable[[], str] = now,
        file: Path | None = None,
        boards: Boards | None = None,
        cards: Cards | None = None,
        agents: Assignments | None = None,
        directors: Callable[[], Sequence[Login]] | None = None,
        runners: Runners | None = None,
    ):
        self._agents, self._directors, self._runners = agents, directors, runners
        self._store, self._clock, self._lock, self._file = PlanStore(ledger), clock, ledger.lock, file
        self._boards, self._cards = boards, cards
        self._arming = threading.Lock()  # one arming at a time: Card creates, then the plan writes, without a transaction in common

    def _lines(self) -> list[tuple[str, str]]:
        """The working boards, as (id, name), in the order of Card's lines (`Boards.working`): Board's rows alone, no card read; none when
        Card is not wired."""
        return [(b.id, b.name) for b in self._boards.working()] if self._boards is not None and self._cards is not None else []

    def _names(self, intakes: Iterable[m.Intake]) -> dict[str, str]:
        """The name of each board these intakes are on, by its id: one read of the ledger for all of them."""
        boards = {i.board for i in intakes if i.board}
        named = self._boards.named(f"board:{b}" for b in boards) if self._boards is not None and boards else {}
        return {b: named.get(f"board:{b}", "") for b in boards}

    def _called(self, intakes: Iterable[m.Intake]) -> dict[str, str]:
        """The display name of each Director these intakes are addressed to, by their login, as every view says a party (`Assignments.names`)."""
        keys = {i.addressee: caller_key(director(i.addressee)) for i in intakes if i.addressee}
        named = self._agents.names(keys.values()) if self._agents is not None and keys else {}
        return {login: named.get(k, "") for login, k in keys.items()}

    def _shown(self, i: m.Intake) -> IntakeView:
        return IntakeView.of(i, board_name=self._names([i]).get(i.board, ""), addressee_name=self._called([i]).get(i.addressee, ""))

    def _on_boards(self, boards: Iterable[str], code: str) -> None:
        """INVALID `code` unless every one of `boards` is a board of the instance."""
        have = {b for b, _ in self._lines()}
        if unknown := next((b for b in boards if b not in have), None):
            raise invalid(code, f"coupe non admise : pas de board {unknown!r}" if code == "CUT" else f"pas de board {unknown!r}")

    def issues(self, fresh: bool = False, boards: Sequence[str] = ()) -> PlanIssues:
        """The issues of every group of every board (of `boards` alone, when given), read on GitHub through Card (`fresh`: asked anew; never otherwise), each once, those
        already taken into the plan left out (dropped or merged included). A group GitHub does not answer for is said in `failure`."""
        if self._boards is None or self._cards is None:
            return PlanIssues(issues=[])
        with self._lock:
            known = {i.source for i in self._store.all()}
        found: dict[str, PlanIssue] = {}
        failures: list[str] = []
        asked = {board: groups for board, groups in self._boards.issue_groups.on_every_board().items() if not boards or board in boards}
        named = self._boards.named(f"board:{board}" for board in asked)
        for board, group in ((board, group) for board, groups in asked.items() for group in groups):
            try:
                read = self._cards.arming.issues(board, group, fresh)
            except DomainError as e:
                failures.append(e.why)
                continue
            for x in read.issues:
                found.setdefault(x.issue.ref, PlanIssue(
                    source=x.issue.ref, number=x.issue.number, title=x.issue.title, body=x.issue.body, url=x.issue.url,
                    board=board, board_name=named.get(f"board:{board}", ""), group=group, card=x.card,
                ))  # fmt: skip
        return PlanIssues(
            issues=[i for i in found.values() if f"issue:{i.source}" not in known], failure="; ".join(dict.fromkeys(failures))
        )

    def take(self, req: TakeIssue, caller: Caller) -> IntakeView:
        """An issue of a board's group taken into the plan, raw: from then on it is an intake like an idea, and the group offers it no more.
        Taking one already taken gives the intake it made."""
        if self._cards is None:
            raise not_found("NOT_FOUND", "pas d'issue à prendre")
        read = self._cards.arming.issues(req.board, req.group)
        if (x := next((x for x in read.issues if x.issue.number == req.number), None)) is None:
            raise refused("NOT_IN_GROUP", f"l'issue #{req.number} de {read.repository} n'est pas dans le groupe « {read.group.label} »")
        source = f"issue:{x.issue.ref}"
        with self._lock, self._store.transaction():
            if (had := next((i for i in self._store.all() if i.source == source), None)) is not None:
                return self._shown(had)
            made = m.Intake(
                id=0, source=source, title=x.issue.title.splitlines()[0][:TITLE_MAX] if x.issue.title.strip() else x.issue.ref,
                brief=x.issue.body.strip(), created_at=self._clock(), created_by=caller_key(caller), board=read.board, grp=read.group.id,
                seq=self._store.next_seq(),
            )  # fmt: skip
            return self._shown(self._found(self._store.add(made)))

    def arm(self, key: str, caller: Caller) -> CardView:
        """A ready intake born as a card, by Card's common creation: `NewCard` for an idea, `Arm` for an issue. Once: an intake that has its
        card is refused (ARMED), so is one not ready (NOT_READY). The intake then reads its card's state, which no change of the plan can
        undo. One arming at a time, under a lock of its own (the ledger's is not held while Card reaches GitHub). Arming starts production and spends
        budget: the Director's act alone, a session is refused (DIRECTOR) before anything is read or taken (ADR 0110 D3)."""
        if not is_director(caller):
            raise refused("DIRECTOR", "armer une entrée est l'acte du Directeur")
        if self._cards is None:
            raise not_found("NOT_FOUND", "pas de carte à armer")
        with self._arming:
            i, blockers = self._free(key)
            who = self._addressee(i.addressee)  # still active: a login revoked since the decision refuses the arming
            received = prompts.received(self._with_handoffs(blockers))  # frozen here: a later deposit does not change the card's brief
            born: NewCard | Arm = (
                NewCard(title=i.title, brief="\n\n".join(x for x in (i.brief, received) if x), board=i.board, type=i.type, director=who)
                if i.source == "idea"
                else Arm(board=i.board, group=i.grp, issue=int(i.source.rpartition("#")[2]), type=i.type, director=who, brief=received)
            )
            card = self._cards.create(born, caller)
            with self._lock, self._store.transaction():
                self._store.update(replace(self._found(i.id), card=card.id))
            return card

    def addressees(self) -> list[PlanAddressee]:
        """The Directors an intake may be addressed to: the active logins. A file outside the ledger, read when the triage opens, never polled."""
        return [PlanAddressee(login=x.login, name=x.name) for x in self._logins() if x.state == "active"]

    def _logins(self) -> Sequence[Login]:
        return self._directors() if self._directors is not None else []

    def _addressee(self, login: str) -> str:
        """`login` as an addressee: empty is nobody; otherwise an active login, or ADDRESSEE. Written once, for the decision and the arming."""
        login = login.strip()
        if login and not any(x.login == login and x.state == "active" for x in self._logins()):
            raise invalid(
                "ADDRESSEE", f"{login!r} n'est pas un Directeur actif : on n'adresse une entrée qu'à un Directeur qui peut la recevoir"
            )
        return login

    def arming(self, key: str) -> PlanArming:
        """What arming `key` would meet: the load of the board it would be armed on, its place (`capacity`, 0: no limit), what works and what
        waits there. Asked when the Director opens the arming, never polled; the ledger, and the files of the logins and the runners (the addressee's name and workshop)."""
        if self._cards is None or self._boards is None:
            raise not_found("NOT_FOUND", "pas de board où armer")
        i, blockers = self._free(key)
        line = next((b for b in self._cards.reads.lines().boards if b.board == i.board), None)
        if line is None:
            raise not_found("NOT_FOUND", f"pas de board {i.board!r}")
        if line.problem:
            raise refused("BOARD_PROBLEM", f"le board {line.board_name} ne se lit plus : {line.problem}")
        capacity = self._boards.pace.capacity(i.board)
        who = next((x for x in self._logins() if x.login == i.addressee), None) if i.addressee else None
        runner = next((r for r in self._runners.list() if r.id == self._runners.of(i.addressee)), None) if who and self._runners else None
        return PlanArming(
            key=key, board=line.board, board_name=line.board_name, capacity=capacity, running=line.running, queued=line.queued,
            full=0 < capacity <= line.running, paused=line.paused, addressee=i.addressee, addressee_name=who.name if who else "",
            runner_name=runner.name if runner and runner.id != HUB else "", absent=runner.absent if runner else "",
            received=[b for b in self._with_handoffs(blockers) if b.card is not None],
        )  # fmt: skip

    def _free(self, key: str) -> tuple[m.Intake, list[BlockerView]]:
        """The intake `key`, if it may be armed, or the refusal that says why not: it has its card (ARMED), it is not ready (NOT_READY),
        something still blocks it (BLOCKED, the blockers named); with it, its blockers, all finished. The ledger alone: what Card says is read outside the lock, as `read` does."""
        with self._lock:
            i, everyone, blocks = self._found(m.number(key)), self._store.all(), self._store.blocks()
        if i.card is not None:
            raise refused("ARMED", f"{key} a déjà sa carte : #{i.card}")
        if i.triage != "ready":
            raise refused("NOT_READY", "seule une entrée prête s'arme")
        alive = [x for x in everyone if x.triage not in ("dropped", "merged")]
        seen = self._progress(alive)
        blockers = self._blocking(blocks, everyone, alive, seen).get(i.id, [])
        waiting = [b for b in blockers if b.holds]
        if waiting:
            raise refused(
                "BLOCKED",
                f"{key} attend " + ", ".join(f"{b.key} « {b.title} »" + (" (en échec)" if b.phase == "failed" else "") for b in waiting),
            )
        return i, blockers

    def _with_handoffs(self, blockers: list[BlockerView]) -> list[BlockerView]:
        """`blockers` with the handoff of each one's card: its type and the version a green decision closed. One batch of Card's, the ledger alone."""
        if self._cards is None or not any(b.card for b in blockers):
            return blockers
        found = {h.card: h for h in self._cards.deposits.handoffs([b.card for b in blockers if b.card])}
        return [
            b.model_copy(update={"handoff_type": h.type, "handoff": h.version}) if (h := found.get(b.card or 0)) else b for b in blockers
        ]

    def _blocking(
        self, blocks: list[tuple[int, int]], everyone: list[m.Intake], alive: list[m.Intake], seen: dict[int, IntakeProgress]
    ) -> dict[int, list[BlockerView]]:
        """Who blocks each intake still alive, read now: the graph over the survivors of the merges, a dropped blocker left out, each blocker's
        phase read from its card. Never kept."""
        by = graph.blockers_of(blocks, _merged(everyone))
        by_id = {i.id: i for i in alive}
        out: dict[int, list[BlockerView]] = {}
        for n, blockers in by.items():
            if n not in by_id:
                continue
            made = []
            for b in sorted(blockers):
                if (x := by_id.get(b)) is None:
                    continue
                phase = seen[b].phase if b in seen else ("working" if x.card is not None else "")
                made.append(BlockerView(key=m.intake_key(b), title=x.title, phase=phase, holds=phase != "finished", card=x.card))
            out[n] = made
        return out

    def sync(self) -> None:
        """The plan's file read into the ledger, as the boards' folder is: a valid file becomes the definition, a missing one gives the
        defaults, a wrong one leaves the last valid definition standing and the problem is kept beside it. Idempotent."""
        found = files.read(self._file)
        with self._lock:
            kept, was = self._store.definition()
        text, problem = kept, ""
        try:
            definition.horizons(found or "")
            definition.recruits(found or "")
            text = found or ""
        except ValueError as e:
            problem = str(e)
        if (text, problem) == (kept, was):
            return  # nothing changed: the pass writes nothing, so the ledger's mark stays
        with self._lock, self._store.transaction():
            self._store.define(text, problem, self._clock())

    def recruits(self) -> list[PlanRecruit]:
        """The plan's team (card 346), as `plans/plan.toml` lists it, in its order: each agent with its name and face, and whether a
        conversation of the Director with it about the plan runs or waits for his answer. An agent the instance does not declare is listed by
        its word. The team's agents alone are asked for (`agent_personas`), never what every agent of the instance costs; the agents' files are
        read, the lock is not held for it."""
        with self._lock:
            team = definition.recruits(self._store.definition()[0])
        known = self._agents.agent_personas(team) if self._agents else {}
        mine = (
            [a for a in self._agents.owned_by([OWNER])[OWNER].assignments if a.thread == "talk" and not a.archived] if self._agents else []
        )
        return [
            PlanRecruit(
                agent=id,
                agent_name=a.name if (a := known.get(id)) else id,
                has_face=bool(a and a.has_face),
                title=a.title if a else "",
                description=a.description if a else "",
                working=any(t.current is not None and t.current.busy for t in mine if t.role == id),
                awaits=any(t.current is not None and t.current.awaits for t in mine if t.role == id),
            )
            for id in team
        ]

    def talk(
        self,
        agent: str,
        text: str,
        caller: Caller = DIRECTOR,
        *,
        conversation: str = "",
        new: bool = False,
        files: Sequence[Attachment] = (),
    ) -> Told:
        """A message from the Director to a recruit of the plan (card 346, ADR 0110 D11, ADR 0079), in one of their conversations about it:
        an assignment of the recruit owned by `plan:plan` (`Assignments.converse` at a place, the one door: its refusals are its own,
        `DIRECTOR`, `PAUSED` and `UNKNOWN`), named `talk-plan-<agent>`, working in the instance's folder, read-only, told who it speaks to
        and where to read the plan (`prompts.talk`). The conversation named, a new one if `new`, else the newest not archived. Refused for an
        agent that is none of the team (`NOT_RECRUIT`): the agent's own page still talks to it (ADR 0050)."""
        if self._agents is None or self._file is None:
            raise not_found("NOT_FOUND", "pas d'instance où parler du plan")
        with self._lock:
            team = definition.recruits(self._store.definition()[0])
        if agent not in team:
            raise refused(
                "NOT_RECRUIT", f"{agent} n'est pas de l'équipe du plan : il se recrute dans `plans/plan.toml` avant qu'on lui parle"
            )
        known = {a.id: a for a in self._agents.agents().agents}
        who = (a.name if (a := known.get(agent)) else "") or agent
        workdir = self._file.parent.parent
        birth = Birth(
            role=agent,
            owner=OWNER,
            title=clipped_title(f"{who} · {THREAD}"),
            cwd=str(workdir),
            brief=prompts.talk(str(workdir)),
            read_only=True,
        )
        return self._agents.tell(
            Conversation(agent=agent, text=text, at=birth, conversation=conversation, new=new, files=list(files)), caller
        )

    def talks(self, agent: str) -> Talks:
        """The conversations `agent` holds with the Director about the plan, newest first, archived ones too, and how it is held to read
        them (`Talks.read_only`, the board's default)."""
        mine = (
            [a for a in self._agents.owned_by([OWNER])[OWNER].assignments if a.thread == "talk" and a.role == agent] if self._agents else []
        )
        return Talks(conversations=mine)

    def named(self, owners: Iterable[str]) -> dict[str, str]:
        """What Agent shows of the plan's owner (card 89, 346): `plan:plan` is « Planification », when it is among `owners`."""
        return {OWNER: THREAD} if OWNER in set(owners) else {}

    def _horizons(self) -> tuple[str, ...]:
        text, _ = self._store.definition()
        return definition.horizons(text)

    def read(self, cut: c.Cut, caller: Caller = DIRECTOR) -> PlanView:
        """The plan at a cut. The tile is the smallest unit that is not already an axis: with rows none, the features and the free intakes;
        with rows feature or board, the intakes; in the view of one feature (its scope), its intakes. Every column and row the cut declares
        is there, empty or not, with the one for what has none. Limited to `cut.boards`, it keeps the intakes of those boards and those without a
        board, the features that have an intake on them (shown whole), the releases of those features; the rule is written here, once. `yours` is the caller's: the frontier's intakes addressed to their login (a
        named Director's alone; the anonymous one has none)."""
        c.checked(cut)
        self._on_boards(cut.boards, "CUT")
        with self._lock:
            intakes, (_, problem), horizons, features, blocks, releases = (
                self._store.all(),
                self._store.definition(),
                self._horizons(),
                self._store.features(),
                self._store.blocks(),
                self._store.releases(),
            )
        by_rel = {r.id: r for r in releases}
        features = [
            replace(f, horizon=by_rel[f.release].horizon if f.release is not None else f.horizon) for f in features
        ]  # the release's horizon wins
        by_id = {f.id: f for f in features}
        scope = None
        if cut.scope != "all" and (scope := by_id.get(m.feature_number(cut.scope))) is None:
            raise not_found("NOT_FOUND", f"pas de feature {cut.scope!r}")
        alive = [i for i in intakes if i.triage not in ("dropped", "merged")]
        seen = self._progress(alive)
        names, called = self._names(alive), self._called(alive)
        views = {i.id: IntakeView.of(i, seen.get(i.id), _own(i, by_id), names.get(i.board, ""), called.get(i.addressee, "")) for i in alive}
        armed = {n for n, v in views.items() if v.progress is not None or v.card is not None}
        for n, blockers in self._blocking(blocks, intakes, alive, seen).items():
            blocked = any(b.holds for b in blockers)
            views[n] = views[n].model_copy(update={"blockers": blockers, "blocked": blocked})
        for n, v in views.items():
            views[n] = v.model_copy(update={"frontier": v.triage == "ready" and n not in armed and not v.blocked})
        edge = [b for v in views.values() if v.frontier for b in v.blockers]  # the handoffs are read for the frontier alone
        found = {b.key: b for b in self._with_handoffs(edge)}
        for n, v in views.items():
            if v.frontier:
                views[n] = v.model_copy(update={"blockers": [found[b.key] for b in v.blockers]})
        held = {f.id: [views[i.id] for i in alive if i.feature == f.id] for f in features}

        def shown(f: m.Feature) -> FeatureView:
            return FeatureView.of(
                f,
                progress.of_feature(held[f.id]),
                held[f.id] if f is scope else None,
                [v.key for v in held[f.id] if v.frontier],
                release_name=by_rel[f.release].name if f.release is not None else "",
            )

        sorted_in = {
            i.feature for i in intakes
        }  # every intake, the dropped and merged included: a release that had one at least is not empty
        made = [
            ReleaseView.of(
                r,
                progress.release_state(bool(r.delivered_at), p, any(f.id in sorted_in for f in features if f.release == r.id)),
                p,
                [m.feature_key(f.id) for f in features if f.release == r.id],
            )
            for r in releases
            for p in [progress.of_feature([v for f in features if f.release == r.id for v in held[f.id]])]
        ]
        out = {r.key for r in made if r.state == "delivered"}  # a delivered release leaves the read: its features and their intakes with it
        gone = {f.id for f in features if f.release is not None and m.release_key(f.release) in out}
        features = [f for f in features if f.id not in gone]
        alive = [i for i in alive if i.feature not in gone]

        want = set(cut.boards)
        sortable = alive  # the sorting keeps every raw intake with no board, whatever its feature
        shown_releases = [r for r in made if r.state != "delivered"]
        if want:
            on = {i.feature for i in alive if i.board in want}
            features = [f for f in features if f.id in on]
            sortable = [i for i in alive if i.board in want or not i.board]
            alive = [i for i in sortable if i.feature is None or i.feature in on]
            filed = {m.release_key(f.release) for f in features if f.release is not None}
            shown_releases = [r for r in shown_releases if r.key in filed]
        boards = [(b, n) for b, n in self._lines() if not want or b in want] if cut.rows == "board" else []
        row = _row_of(cut.rows, boards)
        whole = cut.rows == "none" and scope is None
        visible = [i for i in alive if scope is None or i.feature == scope.id]
        sorting = [i for i in sortable if scope is None or i.feature == scope.id]
        axis = [r.key for r in shown_releases] if cut.columns == "release" else list(horizons)
        home = _home(cut.columns, horizons)

        def column(h: str) -> ColumnView:
            tiles = [TileView(kind="feature", feature=shown(f)) for f in features if whole and home(f, "") == h]
            tiles += [
                TileView(kind="intake", intake=views[i.id], row=row(i)) for i in visible
                if i.id not in armed and (i.feature is None or not whole) and home(by_id[i.feature] if i.feature is not None else None, i.horizon) == h
            ]  # fmt: skip
            return ColumnView(key=h, tiles=tiles)

        mine = caller.ref if is_director(caller) else ""
        live = ColumnView(
            key=definition.LIVE,
            live=True,
            tiles=[TileView(kind="intake", intake=views[i.id], row=row(i)) for i in visible if i.id in armed],
        )
        rows = (
            [RowView(key=m.feature_key(f.id), name=f.title, feature=shown(f)) for f in features]
            if cut.rows == "feature"
            else [RowView(key=k, name=n) for k, n in boards]
        )
        return PlanView(
            cut=cut, yours=[v for v in views.values() if v.frontier and mine and v.addressee == mine and (not want or v.key in {m.intake_key(i.id) for i in alive})], columns=[live, *(column(h) for h in (*axis, ""))], rows=[*rows, RowView(key="")] if cut.rows != "none" else [],
            feature=shown(scope) if scope else None, releases=shown_releases, triage=[views[i.id] for i in (sorted(sorting, key=lambda i: not i.board) if want else sorting) if i.triage == "raw" and i.id not in armed], problem=problem,
        )  # fmt: skip

    def counts(self, caller: Caller = DIRECTOR) -> PlanCounts:
        """What the plan, read whole, has waiting for the Director, counted: what the console says of it on every page."""
        plan = self.read(c.Cut(), caller)
        return PlanCounts(yours=len(plan.yours), triage=len(plan.triage))

    def _progress(self, alive: list[m.Intake]) -> dict[int, IntakeProgress]:
        """What each armed intake reads of its card, by the intake's number: a card the plan wrote down, or the card an issue was armed
        from on its board (found by the issue). One batch for all of them; none when there is no Card."""
        if self._cards is None:
            return {}
        ids = [i.card for i in alive if i.card is not None]
        issues = [i.source.removeprefix("issue:") for i in alive if i.card is None and i.source.startswith("issue:")]
        if not ids and not issues:
            return {}
        found = self._cards.progress(ids=ids, issues=issues)
        by_issue = {p.issue: p for p in found.values() if p.issue}
        made = {}
        for i in alive:
            p = found.get(i.card) if i.card is not None else by_issue.get(i.source.removeprefix("issue:"))
            if p is not None:
                made[i.id] = progress.of(p)
        return made

    @overload
    def create(self, new: NewIdea, caller: Caller) -> IntakeView: ...
    @overload
    def create(self, new: NewFeature, caller: Caller) -> FeatureView: ...
    @overload
    def create(self, new: NewRelease, caller: Caller) -> ReleaseView: ...
    def create(self, new: NewIdea | NewFeature | NewRelease, caller: Caller) -> IntakeView | FeatureView | ReleaseView:
        """An idea typed in (a raw intake, no card), a feature (a title and its destination, in no horizon yet) or a release (a name and an
        indicative date, last in the order)."""
        title = checked_title(new.name if isinstance(new, NewRelease) else new.title, required=True)
        if isinstance(new, NewRelease):
            when = new.date.strip()
            try:
                if when:
                    instant(f"{when}T00:00:00")
                    if len(when) != 10:
                        raise ValueError(when)
            except ValueError:
                raise invalid("DATE", f"une date indicative s'écrit AAAA-MM-JJ, pas {when!r}") from None
            with self._lock, self._store.transaction():
                return ReleaseView.of(
                    self._release(self._store.add_release(m.Release(id=0, name=title, date=when, seq=self._store.next_release_seq())))
                )
        if isinstance(new, NewFeature):
            with self._lock, self._store.transaction():
                gathered = m.Feature(id=0, title=title, destination=new.destination.strip(), seq=self._store.next_feature_seq())
                return FeatureView.of(self._feature(self._store.add_feature(gathered)))
        if new.board:
            self._on_boards([new.board], "BOARD")
        with self._lock, self._store.transaction():
            made = m.Intake(
                id=0, source="idea", board=new.board, title=title, brief=new.brief.strip(), created_at=self._clock(), created_by=caller_key(caller),
                seq=self._store.next_seq(),
            )  # fmt: skip
            return self._shown(self._found(self._store.add(made)))

    def set(self, key: str, change: m.PlanChange, caller: Caller) -> Changed:
        if change.kind in ("blocked", "triaged", "dropped", "merged", "addressed") and not key.startswith(("feature:", "release:")):
            self._unarmed(
                key
            )  # an armed intake is read from its card: dropping, merging or sorting it again would take it out of the live column
        if change.kind == "addressed":  # the logins and their avatars are files: read before the ledger's lock is taken, as `arm` does
            change = change.model_copy(update={"addressee": self._addressee(change.addressee)})
        with self._lock, self._store.transaction():
            if key.startswith("release:"):
                undo = self._release_changed(m.release_number(key), change, caller)
            elif key.startswith("feature:"):
                n = m.feature_number(key)
                undo = self._filed(n, change) if change.kind == "filed" else self._feature_placed(n, change)
            else:
                before, everyone = self._found(m.number(key)), {i.id: i for i in self._store.all()}
                if change.kind == "blocked":
                    undo = self._blocked(before, change, everyone)
                elif change.kind == "placed":
                    undo = self._placed(before, change, everyone)
                elif change.kind == "attached":
                    undo = self._attached(before, change, everyone)
                elif change.kind == "addressed":
                    self._store.update(m.applied(before, change, everyone))
                    undo = m.PlanChange.addressed(before.addressee)
                else:
                    after = m.applied(before, change, everyone)
                    if change.kind == "merged":
                        self._no_cycle(self._store.blocks(), _merged([*(x for x in everyone.values() if x.id != after.id), after]))
                    self._store.update(after)
                    undo = m.restoring(before)
        return Changed(key=key, before=undo, after=change)

    def _unarmed(self, key: str) -> None:
        """The intake `key` has no card yet, or ARMED: one born from an issue on its board (found by the issue) counts. Read outside the lock."""
        with self._lock:
            i, alive = self._found(m.number(key)), [x for x in self._store.all() if x.triage not in ("dropped", "merged")]
        if i.card is not None or i.id in self._progress(alive):
            raise refused("ARMED", f"{key} a déjà sa carte : elle n'attend plus rien")

    def _no_cycle(self, edges: list[tuple[int, int]], merged: dict[int, int]) -> None:
        if graph.cyclic(edges, merged):
            raise refused("CYCLE", "une dépendance ne boucle pas : cette décision ferait attendre une entrée après elle-même")

    def _blocked(self, i: m.Intake, change: m.PlanChange, everyone: dict[int, m.Intake]) -> m.PlanChange:
        """`i` made to wait for exactly these intakes. Refused: for itself (BLOCK_SELF), once it is dropped or merged, once it has its card
        (ARMED, checked by `set` before: a card born cannot wait), or if the graph would loop (CYCLE). The change that gives back the blockers it had."""
        blockers = [self._found(m.number(k)).id for k in dict.fromkeys(change.by)]
        if i.id in blockers:
            raise invalid("BLOCK_SELF", "une entrée ne se bloque pas elle-même")
        if i.triage in ("dropped", "merged"):
            raise refused("DROPPED" if i.triage == "dropped" else "MERGED", "une entrée écartée ou fusionnée ne se bloque pas")
        edges = self._store.blocks()
        undo = m.PlanChange.blocked_by(*(m.intake_key(b) for a, b in edges if a == i.id))
        self._no_cycle([(a, b) for a, b in edges if a != i.id] + [(i.id, b) for b in blockers], _merged(list(everyone.values())))
        self._store.set_blockers(i.id, blockers)
        return undo

    def _found(self, n: int) -> m.Intake:
        if (i := self._store.get(n)) is None:
            raise not_found("NOT_FOUND", f"pas d'entrée {m.intake_key(n)!r}")
        return i

    def _release(self, n: int) -> m.Release:
        if (r := self._store.release(n)) is None:
            raise not_found("NOT_FOUND", f"pas de release {m.release_key(n)!r}")
        return r

    def _open(self, n: int) -> m.Release:
        """The release `n` while it may still be composed, or DELIVERED: a delivery freezes its features."""
        if (r := self._release(n)).delivered_at:
            raise refused("DELIVERED", f"{m.release_key(n)} est livrée : sa composition est figée")
        return r

    def _release_changed(self, n: int, change: m.PlanChange, caller: Caller) -> m.PlanChange:
        """A release put in a horizon, or delivered: the Director's act alone (DIRECTOR), once, which freezes it. A delivery is not undone."""
        if change.kind == "delivered":
            if not is_director(caller):
                raise refused("DIRECTOR", "livrer une release est l'acte du Directeur")
            r = self._open(n)
            self._store.update_release(replace(r, delivered_at=self._clock(), delivered_by=caller_key(caller)))
            return change
        if change.kind != "placed":
            raise invalid("CHANGE", "une release se place ou se livre, rien d'autre")
        r = self._open(n)
        self._known(change.horizon)
        self._store.update_release(replace(r, horizon=change.horizon))
        return m.PlanChange.placed(r.horizon)

    def _filed(self, n: int, change: m.PlanChange) -> m.PlanChange:
        """A feature filed in a release, whose horizon it takes (its own goes), or taken out and put in the horizon the change says. Refused
        once the release it leaves or joins is delivered (DELIVERED). The change that puts it back."""
        f = self._feature(n)
        if f.release is not None:
            self._open(f.release)
            undo = m.PlanChange.filed(m.release_key(f.release))
        else:
            back = m.position(n, f.horizon, _forder({x.id: x for x in self._store.features()}, f.horizon), m.feature_key)
            undo = m.PlanChange.filed("", horizon=back.horizon, after=back.after)
        if change.release:
            self._store.update_feature(replace(f, release=self._open(m.release_number(change.release)).id, horizon=""))
            return undo
        self._known(change.horizon)
        features = {x.id: x for x in self._store.features()}
        after = m.feature_number(change.after) if change.after else None
        into = _forder(features, change.horizon)
        if after is not None and (after == n or after not in into):
            raise invalid("AFTER", "la place demandée n'est pas dans cet horizon")
        self._store.update_feature(replace(f, release=None, horizon=change.horizon))
        self._number_features(m.inserted(into, n, after))
        return undo

    def _feature(self, n: int) -> m.Feature:
        if (f := self._store.feature(n)) is None:
            raise not_found("NOT_FOUND", f"pas de feature {m.feature_key(n)!r}")
        return f

    def _known(self, horizon: str) -> None:
        if horizon and horizon not in self._horizons():
            raise invalid("HORIZON", f"horizon inconnu : {horizon!r}")

    def _placed(self, i: m.Intake, change: m.PlanChange, everyone: dict[int, m.Intake]) -> m.PlanChange:
        """`i` put in a horizon after another intake of it; each horizon it touches is numbered again. The change that puts it back."""
        if i.feature is not None:
            raise refused("CONTAINED", "une entrée d'une feature prend l'horizon de sa feature")
        self._known(change.horizon)
        after = m.number(change.after) if change.after else None
        order = _order(everyone, i.horizon)
        undo = m.position(i.id, i.horizon, order)
        into = _order(everyone, change.horizon)
        if after is not None and (after == i.id or after not in into):
            raise invalid("AFTER", "la place demandée n'est pas dans cet horizon")
        if i.horizon != change.horizon:
            self._number([x for x in order if x != i.id])
        self._number(m.inserted(into, i.id, after))
        self._store.update(replace(self._found(i.id), horizon=change.horizon))
        return undo

    def _attached(self, i: m.Intake, change: m.PlanChange, everyone: dict[int, m.Intake]) -> m.PlanChange:
        """`i` attached to a feature, whose horizon it takes: its own goes in the same transaction. Detached (no feature), it is put in the
        horizon the change says, in none by default. The change that puts it back: the feature it had, else its horizon and its place."""
        for held in (i.feature, m.feature_number(change.feature) if change.feature else None):
            if held is not None and (r := self._feature(held).release) is not None:
                self._open(r)  # the composition of a delivered release is frozen down to its intakes
        if i.feature is not None:
            undo = m.PlanChange.attached(m.feature_key(i.feature))
        else:
            back = m.position(i.id, i.horizon, _order(everyone, i.horizon))
            undo = m.PlanChange.attached("", horizon=back.horizon, after=back.after)
        if change.feature:
            self._store.update(replace(i, feature=self._feature(m.feature_number(change.feature)).id, horizon=""))
            return undo
        self._known(change.horizon)
        after = m.number(change.after) if change.after else None
        into = _order(everyone, change.horizon)
        if after is not None and (after == i.id or after not in into):
            raise invalid("AFTER", "la place demandée n'est pas dans cet horizon")
        self._store.update(replace(i, feature=None, horizon=change.horizon))
        self._number(m.inserted(into, i.id, after))
        return undo

    def _feature_placed(self, n: int, change: m.PlanChange) -> m.PlanChange:
        """A feature put in a horizon after another feature of it: what it holds goes with it, nothing else is written."""
        if change.kind != "placed":
            raise invalid("CHANGE", "une feature se place ou se range, rien d'autre")
        self._known(change.horizon)
        features = {f.id: f for f in self._store.features()}
        f = self._feature(n)
        if f.release is not None:
            raise refused("CONTAINED", "une feature d'une release prend l'horizon de sa release")
        after = m.feature_number(change.after) if change.after else None
        order = _forder(features, f.horizon)
        undo = m.position(n, f.horizon, order, m.feature_key)
        into = _forder(features, change.horizon)
        if after is not None and (after == n or after not in into):
            raise invalid("AFTER", "la place demandée n'est pas dans cet horizon")
        if f.horizon != change.horizon:
            self._number_features([x for x in order if x != n])
        self._number_features(m.inserted(into, n, after))
        self._store.update_feature(replace(self._feature(n), horizon=change.horizon))
        return undo

    def _number(self, order: list[int]) -> None:
        for seq, n in enumerate(order, 1):
            self._store.update(replace(self._found(n), seq=seq))

    def _number_features(self, order: list[int]) -> None:
        for seq, n in enumerate(order, 1):
            self._store.update_feature(replace(self._feature(n), seq=seq))


def _merged(everyone: list[m.Intake]) -> dict[int, int]:
    """Who stands for whom: each merged intake, the one it joined."""
    return {i.id: i.merged_into for i in everyone if i.triage == "merged" and i.merged_into is not None}


def _home(columns: str, horizons: tuple[str, ...]) -> Callable[[m.Feature | None, str], str]:
    """The column a feature sits in (an intake follows its feature, else its own horizon `own`): its release's key, or its horizon, by the axis."""
    if columns == "release":
        return lambda f, own: m.release_key(f.release) if f is not None and f.release is not None else ""
    return lambda f, own: _declared(f.horizon if f is not None else own, horizons)


def _declared(horizon: str, horizons: tuple[str, ...]) -> str:
    return horizon if horizon in horizons else ""


def _own(i: m.Intake, features: dict[int, m.Feature]) -> str:
    """An intake's effective horizon: its own, else its feature's."""
    return features[i.feature].horizon if i.feature is not None else i.horizon


def _row_of(rows: str, boards: list[tuple[str, str]]) -> Callable[[m.Intake], str]:
    """The row an intake sits in: its feature's key, its board's id (when the board is one the plan knows), else the one for what has none."""
    if rows == "feature":
        return lambda i: m.feature_key(i.feature) if i.feature is not None else ""
    known = {b for b, _ in boards}
    return (lambda i: i.board if i.board in known else "") if rows == "board" else (lambda i: "")


def _order(everyone: dict[int, m.Intake], horizon: str) -> list[int]:
    """The free intakes of a horizon, in order: one with a feature has no horizon of its own."""
    return [i.id for i in sorted(everyone.values(), key=lambda x: (x.seq, x.id)) if i.horizon == horizon and i.feature is None]


def _forder(features: dict[int, m.Feature], horizon: str) -> list[int]:
    return [f.id for f in sorted(features.values(), key=lambda x: (x.seq, x.id)) if f.horizon == horizon]
