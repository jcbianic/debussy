"""writing: `Writing`, a line written to a card's journal by its kind's rule, and told to the one it is for, private to the brick (neither exported
nor pinned). `Cards.write` judges who may write the line and its values; here each kind has its rule, in one table (`_kinds`): what it reads first, the
lock released, and what it refuses or writes in the one transaction, which keeps the files the line carries. The words are the pure `lines.py`'s.

    write(key, line, caller)                 the line written, what follows it, then ONE message to its handler or to whom it answers; its kind's answer
    retell(key, line, text, caller, files)   the answer at a line of the journal told again to whom asked its question; nothing is written
    demand(c, req, caller, put)              what the Director asks for a step ahead, written in the caller's transaction: a birth's, a decision's"""

from __future__ import annotations

import builtins
from collections.abc import Callable, Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from functools import partial
from typing import Any

from debussy.agent import Assignments, AssignmentTell
from debussy.artifact import Artifacts, version_of
from debussy.card import boxes
from debussy.card import branches as bs
from debussy.card import journal as j
from debussy.card import lines as ln
from debussy.card import measure as ms
from debussy.card import model as d
from debussy.card.board import Board as Boards
from debussy.card.deposits import Deposits
from debussy.card.diffs import Diffs, _Seen
from debussy.card.journal import Words
from debussy.card.model import CardEntry, Choice, Lent, Reply
from debussy.card.pass_ import Pass
from debussy.card.reading import Reading
from debussy.card.store import CardStore
from debussy.card.views import (
    Answered,
    Answers,
    Ask,
    Branch,
    Branched,
    Comment,
    Commented,
    Comments,
    Decide,
    Decided,
    JournalLine,
    Progress,
    Review,
    Reviewed,
    Walk,
    Write,
    Writes,
    Written,
)
from debussy.cycle import Cycles, GateView
from debussy.journal import Entry, Journal
from debussy.kernel.caller import Caller, is_director, shown
from debussy.kernel.errors import DomainError, invalid, refused
from debussy.kernel.media import Media
from debussy.session import Attachment, Sessions, Told, check_files, with_files
from debussy.worksite import Worksites


class _Passed(Exception):
    """A line that changed the gate of a decision since it was read (`Writing.write` turns it into STALE once the lock is released)."""

    def __init__(self, line: Entry, seen: int) -> None:
        super().__init__()
        self.line, self.seen = line, seen


@dataclass(frozen=True)
class _Pen:
    """What `Writing.write` hands a kind's rule in its transaction: `put`, the one write to the card's journal (the entry comes back
    placed, so a rule that writes two reads the first), and `keep`, the files a line carries kept by the card (their names, ADR 0080)."""

    put: Callable[[Entry], Entry]
    keep: Callable[[Sequence[Attachment]], builtins.list[str]]


_ToDecide = tuple[dict[int, Sequence[str]], Lent | None, builtins.list[Lent], builtins.list[_Seen]]


@dataclass(frozen=True)
class _Penned:
    """What a kind's rule hands back once its lines are in the journal: `view`, the answer `Cards.write` gives, built with the lock
    released from what the telling came to (`told`, `why`); `said`, what is told (empty: no one) and `route`, to whom (none: the card's
    handler); `then`, what follows first with the lock released."""

    view: Callable[[str, str], object]
    said: str = ""
    route: d.Route | None = None
    then: Callable[[], object] | None = None


class Writing:
    def __init__(
        self,
        store: CardStore,
        lock: Any,
        journals: Journal,
        media: Media,
        artifacts: Artifacts,
        reading: Reading,
        sessions: Sessions,
        agents: Assignments,
        boards: Boards,
        pass_: Pass,
        worksite: Worksites,
        deposits: Deposits,
        diffs: Diffs,
        *,
        cycle_for: Callable[[str], Cycles],
        clock: Callable[[], str],
    ):
        """The objects `Cards` holds. Read first, with the lock released: `deposits`, the text of a file commented at a line, `diffs`, the diff a review is
        held against, `sessions` and `agents`, who asked the question a line answers. `media`: where the files a line carries are kept. Once the
        line is written: `worksite`, the servers a decision ends, and `pass_`, whom it is told to."""
        self._store, self._lock, self._journals, self._media, self._artifacts = store, lock, journals, media, artifacts
        self._reading, self._sessions, self._agents, self._boards, self._pass = reading, sessions, agents, boards, pass_
        self._worksite, self._deposits, self._diffs, self._cycle_for, self._clock = worksite, deposits, diffs, cycle_for, clock
        self._kinds: dict[type, tuple[Callable[[str, Any], object] | None, Callable[[CardEntry, Any, Caller, _Pen, Any], _Penned]]] = {
            Write: (lambda key, line: self._asker(key, line.to), self._written),
            Decide: (
                self._read_to_decide,
                self._decided,
            ),
            Ask: (None, self._demanded),
            Progress: (None, self._progressed),
            Walk: (None, self._walked),
            Branch: (None, self._branched),
            Comments: (self._sources_of, self._commented),
            Review: (self._diffs._seen, self._reviewed),
            Answers: (None, self._replied),
            ln.Measure: (None, self._measured),
        }

    def write(self, key: str, line: Writes[object], caller: Caller) -> object:
        """`line`, permitted and checked, written to the card's journal: what its kind reads first, the lock released (`_kinds`); in ONE transaction
        the card read, not archived, the kind's own rule (`_written`, `_decided`, `_demanded`, `_progressed`, `_walked`, `_branched`, `_measured`,
        `_commented`, `_reviewed`, `_replied`: it refuses, or writes through the pen, which keeps its files too) all or none; then, the lock
        released, what follows, ONE message to whom the line is for (its handler, or whom it answers; a kind that says nothing tells no one),
        and the kind's own answer, with what the telling came to."""
        first, rule = self._kinds[type(line)]
        read = first(key, line) if first is not None else None
        try:
            with self._lock, self._store.transaction(), self._keeping() as keep:
                c = self._reading.live(key)
                penned = rule(c, line, caller, _Pen(self._journals.write, partial(keep, c.id)), read)
        except _Passed as late:  # raised with the lock released: the names of the sessions are read apart
            raise self._stale(late.line, late.seen) from None
        if penned.then is not None:
            penned.then()
        told, why = self._pass.tell_asker(c, penned.route or d.Route(), penned.said, caller) if penned.said else ("", "")
        return penned.view(told, why)

    def retell(self, key: str, line: int, text: str, caller: Caller, files: list[Attachment] | None) -> Told:
        """The answer at `line` of the card's journal, told again as `write` composed it (with what the line attached, and `text` after
        it when there is one) to whom asked its question, the holder of the post now (`_asker`). Refused (`LINE`) when that line is not
        an answer told to whom asked (it keeps no `for`: the handler's own answers are told as they were)."""
        with self._lock:
            c = self._reading.need(key)
            e = next((e for e in self._journals.of(d.owner(c.id)) if e.id == line), None)
        if e is None or not e.data.get("for"):
            raise invalid("LINE", f"la ligne {line} n'est pas une réponse remise à qui avait posé la question : rien à lui redire")
        if files:
            raise invalid("FILES", "une réponse redite ne porte pas de fichier : ceux de la ligne partent avec elle")
        words = self._reading.vocabulary([c], {c.board: self._cycle_for(c.board)})
        names = [n for n in e.data.get("attached", "").split("\n") if n]
        label = words.get((c.board, c.type), Words()).kinds.get(e.kind, e.kind)
        body = self._with_paths(c, d.line_told(label, j.answered(e), e.text), names) + (f"\n{text}" if text else "")
        route = self._asker(key, j.answered(e))
        if route.kind == "assignment":
            return self._agents.tell(AssignmentTell(name=route.name, text=body), caller)
        if route.kind == "post" and (told := self._pass.tell_post(c, route, body, caller)):
            return told
        raise refused(
            "NOT_TOLD",
            f"la réponse de la ligne {line} n'a personne à qui être redite : son poste ne nomme plus de steward, ou il est en pause",
        )

    def demand(self, c: CardEntry, req: Ask, caller: Caller, put: Callable[[Entry], Entry]) -> Entry:
        """A demand written to the card's journal (`put`), in the caller's transaction: the Director's only, on a card of a board,
        judged by the board's rules on the card's facts (the step, the types)."""
        ln.permitted(req, caller)
        if not c.board:
            raise invalid("NO_BOARD", f"carte {c.id} : sur aucun board, pas de demande (son board en déclare les types d'artefact)")
        cycle = self._cycle_for(c.board).cards
        facts = self._reading.facts(c, *self._reading.journal(c.id))
        step = cycle.demand(facts, req.to.strip(), req.required, req.optional, req.anytime)
        labels = {a.id: a.label for a in cycle.type_of(facts).artifacts}
        text = ln.demand_text(step.label, step.required, step.optional, labels, step.briefs, req.note)
        return put(j.demand(c.id, self._clock(), caller, text, step.state, step.required, step.optional, c.state))

    def _written(self, c: CardEntry, line: Write, caller: Caller, pen: _Pen, route: d.Route) -> _Penned:
        """A line of a kind the card's type declares and lets this caller write (its board's rules, `allow_write`); the core's own
        kinds have their types. Told to its handler, unless it wrote it itself, or it answers a line: then told to whom asked
        (`route`, read first: `_asker`), the line keeping its decision (`for`)."""
        if not c.board:
            raise invalid("NO_BOARD", f"carte {c.id} : sur aucun board, son journal ne prend que ce que le core écrit")
        cycles = self._cycle_for(c.board)
        before = self._reading.facts(c, *self._reading.journal(c.id))
        k = cycles.cards.allow_write(before, line.kind, caller.kind, line.to)
        names = pen.keep(line.files)
        kept = {"for": route.key} if route.key else {}
        e = pen.put(j.written(c.id, self._clock(), caller, k.id, line.text, line.to, c.state, kept, names))
        after = (
            self._after_answers(c) if self._reading.facts(c, *self._reading.journal(c.id)).interactive_at != before.interactive_at else ""
        )
        body = d.line_told(k.label, line.to, line.text) + (f"\n{after}" if after else "")
        return _Penned(
            lambda told, why: Written(entry=self._line(c, e, caller, {c.board: cycles}), told=told, why=why),
            self._with_paths(c, body, names),
            route,
        )

    def _sources_of(self, key: str, line: Comments | Decide) -> dict[int, Sequence[str]]:
        """What a send of comments reads first, the lock released: the lines of each file commented at a line (`source`)."""
        return {r.artifact: self._deposits._source(key, r.artifact)[0] for r in line.comments if r.line}

    def _read_to_decide(self, key: str, line: Decide) -> _ToDecide:
        """What a decision reads first, the lock released: the sources of the files commented at a line, the card's handler and the sessions
        below it (the discussion of a message of the Director is over when none works nor holds a message: `journal.talking`), and, when
        it carries a review (card 560), the card's diff with each comment at its place, git being read only then."""
        sources = self._sources_of(key, line)
        with self._lock:
            c = self._reading.need(key)
        reach = self._reading.reach(c.id)
        diff = self._diffs._seen(key, Review(comments=line.review)) if line.review else []
        return sources, reach.own.current(), [s for depth, _, mine in reach.assigned if depth for s in mine], diff

    def _decided(self, c: CardEntry, line: Decide, caller: Caller, pen: _Pen, read: _ToDecide) -> _Penned:
        """A decision the Director takes on the card, if its board's rules allow it, and the demand asked with it, written after it.
        A session asks for one, never takes it (ADR 0065, D6). The journal is the truth; the message wakes its handler, and a
        refused message leaves the decision taken. Any decision ends the card's servers: starting one again costs nothing. It is
        taken on a reading (`line.seen`): a line that changed its gate since (`journal.GATE`) refuses it, STALE, before the board is
        asked (ADR 0102); the refusal is made of `_Passed`, which `write` turns into it once the lock is released."""
        if not c.board:
            raise invalid("NO_BOARD", f"carte {c.id} : sur aucun board, pas de décision (son board les déclare)")
        journal, held = self._reading.journal(c.id)
        if line.seen > max((e.id or 0 for e in journal), default=0):
            raise invalid(
                "SEEN", f"carte {c.id} : la ligne {line.seen} n'existe pas encore dans son journal : lis la carte avant de décider"
            )
        if j.gate(journal) > line.seen:
            raise _Passed(next(e for e in reversed(journal) if e.id is not None and j.changes_gate(e)), line.seen)
        rules = self._cycle_for(c.board).cards
        sources, handler, below, diff = read
        made, spoken = self._remarked(c, line.comments, caller, pen, sources)
        said = [m.said for m in made] + [f.text for seen in diff for f in seen.found]
        note = ln.returned_note(line.note, said) if said else line.note.strip()
        facts = self._reading.facts(c, journal, held, talking=j.talking(journal, handler, below))
        ok = rules.allow(facts, line.decision, line.option, note)
        ahead = rules.gates(facts)
        names = pen.keep(line.files)
        choice = Choice(ok.decision, ok.option, note, ok.green)
        for m in made:
            pen.put(m.entry)
        _, parts = self._review_lines(c, diff, caller, pen)
        e = pen.put(j.decision(c.id, self._clock(), caller, f"{ok.label} : {ok.option_label}", choice, c.state, line.seen, names))
        asked = self.demand(c, line.ask, caller, pen.put) if line.ask is not None else None
        taken = j.taken(e, self._reading.names([caller]))
        opened = rules.gates(self._reading.facts(c, *self._reading.journal(c.id)))
        return _Penned(
            lambda told, why: Decided(taken=taken, told=told, why=why),
            self._with_paths(
                c,
                self._decision_message(
                    taken.text, ok.green, line.note.strip(), made, spoken, asked.text if asked else "", ahead, opened, parts
                ),
                names,
            ),
            then=lambda: self._decided_then(c, caller),
        )

    @staticmethod
    def _decision_message(
        taken: str,
        green: bool,
        note: str,
        made: Sequence[ln.Remark],
        spoken: Sequence[str],
        asked: str,
        ahead: Sequence[GateView],
        opened: Sequence[GateView],
        review: Sequence[str] = (),
    ) -> str:
        """What the handler is told of a decision: the decision, with the summary for its note when comments came with it, then them,
        then the review's parts (the diff's comments)."""
        text = ln.decision_told(taken, green, note, asked, ahead, opened)
        text += f"\n\n{ln.comments_told(spoken, made, decided=True)}" if made else ""
        return text + "".join(f"\n\n{p}" for p in review)

    def _decided_then(self, c: CardEntry, caller: Caller) -> None:
        """What follows a decision, the lock released: the card's servers end, and when it is a sub-card, its board's reunions are asked,
        for a Go moves no sub-card and may still open a gate that reads them (ADR 0069, D7 bis)."""
        self._worksite.stop(str(c.id), why="verdict")
        if c.parent:
            self._pass.reunions(c.board, caller)

    def _stale(self, line: Entry, seen: int) -> DomainError:
        """The refusal of a decision taken on a reading that `line` outdates: who wrote it, what, and the places (the CLI prints it)."""
        who = shown(line.actor, self._reading.names([line.actor]))
        what = f"a décidé « {line.text} »" if line.kind == "decision" else f"a écrit « {line.text} » ({line.kind})"
        return refused("STALE", f"{who} {what} (ligne {line.id}) depuis votre lecture (ligne {seen}) : relisez la carte")

    def _demanded(self, c: CardEntry, line: Ask, caller: Caller, pen: _Pen, _: None) -> _Penned:
        """What the Director asks for a step ahead of the card (the next one by default): artifacts of its type, each required or
        optional, a line of the core's kind `demand` (refused by its board when the step or a type is not one it serves). The board
        then keeps the card out of the step until the required ones are deposited after the demand. Told to its handler."""
        e = self.demand(c, line, caller, pen.put)
        return _Penned(lambda told, why: Written(entry=self._line(c, e, caller), told=told, why=why), ln.demand_told(e.text))

    def _progressed(self, c: CardEntry, line: Progress, caller: Caller, pen: _Pen, _: None) -> _Penned:
        """Where the card is, in a few words on one line: a line of the core's kind `progress` (ADR 0023), the last one shown with
        its activity. Told to no one."""
        e = pen.put(Entry(d.owner(c.id), self._clock(), caller, "progress", line.text, state=c.state))
        return _Penned(lambda told, why: self._line(c, e, caller))

    def _walked(self, c: CardEntry, line: Walk, caller: Caller, pen: _Pen, _: None) -> _Penned:
        """The Director validates or reopens a step of a walkthrough the card holds: a line `walk` under the step's print, told to no
        one. Refused, `WALK`, when the deposit is not a walkthrough of the card or the step is not in it."""
        held = self._reading.held(c.id)
        steps = held[line.artifact].deposit.steps if line.artifact in held else ()
        if not 1 <= line.step <= len(steps):
            raise invalid("WALK", f"la carte {c.id} ne porte pas l'étape {line.step} du dépôt {line.artifact}")
        step = steps[line.step - 1]
        text = f"étape {line.step} « {step.title} » {'validée' if line.on else 'rouverte'}"
        data = {"artifact": str(line.artifact), "step": str(line.step), "print": step.print, "on": "1" if line.on else "0"}
        e = pen.put(Entry(d.owner(c.id), self._clock(), caller, "walk", text, data=data, state=c.state))
        return _Penned(lambda told, why: Written(entry=self._line(c, e, caller)))

    def _measured(self, c: CardEntry, line: ln.Measure, caller: Caller, pen: _Pen, _: None) -> _Penned:
        """The card's tree measured: one line `measured` of its journal (ADR 0072), compared with the final measures of its board's
        cards that ended in success, read in the transaction that writes it. Told to no one."""
        ended = self._reading.final_measures(c.board, c.id)
        same = self._reading.final_measures(c.board, c.id, line.suite)  # a range never mixes the fast suite and the full one
        figures: dict[str, list[float]] = {}
        for _card, line_of in same:
            for name, value in ms.figures(j.measurement(line_of)).items():
                figures.setdefault(name, []).append(value)
        m = ms.measure(
            line.tree,
            line.report,
            line.timings,
            [j.measurement(e) for _, e in ended],
            suite=line.suite,
            card=c.id,
            reference=ended[0][0].id if ended else None,
            usual=self._cycle_for(c.board).cards.targets.learn(figures) if c.board else None,
        )
        e = pen.put(j.measured(c.id, self._clock(), caller, m, c.state))
        return _Penned(lambda told, why: self._line(c, e, caller))

    def _branched(self, c: CardEntry, line: Branch, caller: Caller, pen: _Pen, _: None) -> _Penned:
        """The card declares the head and the base its diff is read on in one repository (ADR 0103): a line `branch` of its journal,
        the last of a repository winning whole (no base: the default one). Names are exact branch names, checked as names only; a
        head that is not pushed yet is no refusal. Told to no one; the answer says how the repository is read now, git asked with
        the lock released."""
        if not c.board:
            raise invalid("NO_BOARD", f"carte {c.id} : sans board, elle n'a pas de dépôt")
        repositories = self._boards.repositories(c.board)
        ids = [r.id for r in repositories]
        repo = line.repository or next((r.id for r in repositories if r.default), "")
        if repo not in ids:
            raise invalid("REPOSITORY", f"carte {c.id} : pas de dépôt {repo!r} sur son board ; ses dépôts : {', '.join(ids) or 'aucun'}")
        e = pen.put(j.branch_declared(c.id, self._clock(), caller, repo, line.head, line.base, c.state))
        journal, held = self._reading.journal(c.id)

        def read(told: str, why: str) -> Branched:
            wants, changes = self._diffs._branch(c, journal, held, only=repo)
            return Branched(line=self._line(c, e, caller), source=bs.said(wants[0], changes.reads[0], changes.copied[0], changes.fresh[0]))

        return _Penned(read)

    def _commented(self, c: CardEntry, line: Comments, caller: Caller, pen: _Pen, sources: Mapping[int, Sequence[str]]) -> _Penned:
        """Comments on artifacts deposited on the card, a line each, all or none, told to its handler in one message that sums them
        up, unless it commented itself. What each is made on, and what it may be there, is `lines.remark`'s: a capture (a text, the
        Director's mark, or both; the last mark of a key and config holds for the capture's commit), a zone of one, any other
        artifact but a questionnaire as a whole, a line or a range of a file's text (`sources`: its lines, read first with the lock
        released, as `source` numbers them; the first line's text is kept), a box of a dag. A comment moves nothing."""
        made, spoken = self._remarked(c, line.comments, caller, pen, sources)
        for m in made:
            pen.put(m.entry)
        body = ln.comments_told(spoken, made)
        text = "\n".join(m.said for m in made)
        return _Penned(lambda told, why: Commented(text=text, count=len(made), told=told, why=why), body)

    def _remarked(
        self, c: CardEntry, comments: Sequence[Comment], caller: Caller, pen: _Pen, sources: Mapping[int, Sequence[str]]
    ) -> tuple[list[ln.Remark], list[str]]:
        """What a send of comments makes (`ln.remark`: judged on the card as it is, its files kept) and what each says, then where its
        files are; nothing is written: the caller puts the lines, with what else is written with them."""
        journal, held = self._reading.journal(c.id)
        words = self._reading.words_of(c)
        made: list[ln.Remark] = []
        spoken: list[str] = []
        for r in comments:
            a = held.get(r.artifact)
            names = pen.keep(r.files)
            stamp = ln.Stamp(c.id, self._clock(), caller, c.state)
            made.append(
                ln.remark(
                    stamp,
                    r,
                    a,
                    sources.get(r.artifact, ()),
                    partial(self._reading.form, c),
                    names,
                    j.recalled(a, r.line, journal, held, words) if r.mark else None,
                    lambda x: version_of(x, held.values(), j.seals(journal, words)),
                )
            )
            said = made[-1].said
            if a is not None and made[-1].path_as:
                said += f"\n  {made[-1].path_as} : {self._artifacts.path(f'card:{c.id}', a)}"
            spoken.append(self._with_paths(c, said, names))
        return made, spoken

    def _reviewed(self, c: CardEntry, line: Review, caller: Caller, pen: _Pen, read: Sequence[_Seen]) -> _Penned:
        """Comments on lines of the card's diff (ADR 0053), a line of the journal each (the core's kind `comment`), all or none,
        told to its handler in one message grouped by file (one part for each pull request the send was read on, card 319), unless it
        reviewed itself. Each file and line is in the diff of the card's branch as read first (`Diffs._seen`), the line keeping the pull
        request its file was read on; a review moves nothing: no gate, no change of the card's activity."""
        count, parts = self._review_lines(c, read, caller, pen)
        return _Penned(lambda told, why: Reviewed(count=count, told=told, why=why), "\n\n".join(parts))

    def _review_lines(self, c: CardEntry, read: Sequence[_Seen], caller: Caller, pen: _Pen) -> tuple[int, builtins.list[str]]:
        """The comments of a review written to the journal, a line each, and what tells them: the count and a part for each pull request
        the review was read on. Shared by a review and a decision that carries one."""
        parts = []
        count = 0
        for seen in read:
            spoken = []
            for f in seen.found:
                names = pen.keep(f.files)
                pen.put(j.diff_commented(c.id, self._clock(), caller, f.text, f.spot, c.state, names, seen.on.get(f.spot.path, 0)))
                spoken.append((f.place, f.spot, self._with_paths(c, f.text, names)))
            spoken.sort(key=lambda x: x[0])
            parts.append(j.review_message(seen.branch, seen.commit, [(spot, text) for _, spot, text in spoken]))
            count += len(seen.found)
        return count, parts

    def _replied(self, c: CardEntry, line: Answers, caller: Caller, pen: _Pen, _: None) -> _Penned:
        """Answers to questions of questionnaires deposited on the card (an option of each, a note, or both: a note alone is a free
        answer, valid for any question), a line each, all or none, told to its handler in one message, unless it answered itself.
        A closing word (not blank) is written after them, a line of its own, and ends that message; the send's files are kept by
        the card and carried by the closing line, which a send with files writes even with no word (ADR 0080). The last answer to
        a question counts; an answer moves nothing."""
        batch = line.answers
        journal, held = self._reading.journal(c.id)
        sent = None
        if any((x := held.get(a.artifact)) and x.deposit.nodes for a in batch):
            sent = boxes.sendable(
                held, j.box_given(journal, held), [(a.artifact, a.question, a.option) for a in batch], is_director(caller)
            )
            batch = [a.model_copy(update={"artifact": sent.place}) for a in batch]
        chosen = {a.artifact: j.options_chosen(journal, held, a.artifact) for a in batch}
        for a in batch:
            chosen[a.artifact][a.question] = a.option
        said: builtins.list[tuple[str, str]] = []
        entries = []
        for a in batch:
            said.append(ln.answered(c.id, a, chosen[a.artifact], held))
            reply = Reply(a.artifact, a.question, a.option, a.note.strip())
            entries.append(j.answer(c.id, self._clock(), caller, said[-1][0], reply, c.state))
        word = line.closing.strip()
        names = pen.keep(line.files)
        if word or names:
            entries.append(j.closing(c.id, self._clock(), caller, word, c.state, names))
        for e in entries:
            pen.put(e)
        due = self._after_answers(c)
        box = ""
        if sent:
            box = boxes.message(
                sent, said, word, j.box_states(journal, held, sent.type), j.box_states(*self._reading.journal(c.id), sent.type)
            )
        text = "\n".join(t for t, _ in said)
        return _Penned(
            lambda told, why: Answered(text=text, count=len(said), told=told, why=why),
            self._with_paths(c, ln.answers_told(said, word, due, box), names),
        )

    def _line(self, c: CardEntry, e: Entry, caller: Caller, known: Mapping[str, Cycles] | None = None) -> JournalLine:
        """A line just written to the card's journal, as a person reads it (`journal.read`), in its board's words (`known`: read already)."""
        return j.read([e], {c.id: c}, self._reading.names([caller]), self._reading.vocabulary([c], known))[0]

    def _asker(self, key: str, line: int) -> d.Route:
        """To whom the answer to the line `line` of the card's journal goes (`model.answer_route`); the handler for no line. Read before
        the lock, the sessions and the agents read apart: the author of the line is its session's, then its assignment's."""
        if not line:
            return d.Route()
        with self._lock:
            c = self._reading.need(key)
            author = next((e.actor for e in self._journals.of(d.owner(c.id)) if e.id == line), None)
        if author is None or author.kind != "session":
            return d.Route()
        state = self._sessions.states([author.ref]).get(author.ref)
        if state is None or not state.owner.startswith("assignment:"):
            return d.Route()
        a = self._agents.get(state.owner, named=False).assignment
        reach = {s.id for s in self._reading.reach(c.id).sessions}
        return d.answer_route(author.ref, reach, (a.key, a.name, a.owner, a.thread), c.board)

    def _after_answers(self, c: CardEntry) -> str:
        """What the card's decisions will be taken on, read after an answer was written (the lock held): for each decision it is due
        whose pieces are all deposited, hence before the answers, the line that says they will be taken on those pieces deposited after
        them. A fact, not an order. Empty while an interactive deposit still waits (nothing is due) or when no decision is on such pieces."""
        if not c.board:
            return ""
        cycle = self._cycle_for(c.board).cards
        facts = self._reading.facts(c, *self._reading.journal(c.id))
        labels = {a.id: a.label for a in cycle.type_of(facts).artifacts}
        lines = []
        for x in cycle.due(facts):
            if x.on and all(a in facts.deposits for a in x.on):
                pieces = [f"« {labels.get(a, a)} »" for a in x.on]
                what = pieces[0] if len(pieces) == 1 else f"{', '.join(pieces[:-1])} et {pieces[-1]}"
                lines.append(f"Le « {x.label} » se prendra sur {what} déposé{'s' if len(pieces) > 1 else ''} après ces réponses.")
        return "\n".join(lines)

    @contextmanager
    def _keeping(self) -> Iterator[Callable[[int, Sequence[Attachment]], builtins.list[str]]]:
        """The one seam through which a text the Director sends keeps its files (ADR 0080): inside the caller's transaction, `keep(card,
        files)` applies Session's bounds (nothing is written when they refuse), writes the files in the card's media and gives their names;
        whatever is raised afterwards, the files written are dropped, so a refused send leaves none in the card's folder."""
        written: builtins.list[tuple[int, str]] = []

        def keep(card: int, files: Sequence[Attachment]) -> builtins.list[str]:
            check_files([len(f.data) for f in files])
            names = []
            for f in files:
                names.append(self._media.write(card, f.name, f.data))
                written.append((card, names[-1]))
            return names

        try:
            yield keep
        except BaseException:
            for card, name in written:
                self._media.drop(card, name)
            raise

    def _with_paths(self, c: CardEntry, text: str, names: Sequence[str]) -> str:
        """`text` with where the files kept for it are (`with_files`), for the handler to read at their paths, held as written when the card is aside."""
        return with_files(text, [str(self._media.path(c.id, n)) for n in names])
