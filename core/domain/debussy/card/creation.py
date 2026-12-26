"""creation: `Creation`, how a card is born, by each way of being born, private to the brick (neither exported nor pinned).
`Cards.create` judges who may ask it; the rule of each birth is the pure `births.py`'s; here is what each reads first, in one table
(`_births`), and the tail they share: the card written in one transaction, its journal opened, then its handler started.

    card(birth, caller)        the card a birth makes, written, its handler started and its parent card's told
    tunable(board, type)       the post of a card type's handler when it offers a tuning, or refused"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import replace
from typing import Any

from debussy.agent import Assignments
from debussy.card import births as bi
from debussy.card import journal as j
from debussy.card import model as d
from debussy.card import reading as rd
from debussy.card.activity import Activity
from debussy.card.arming import Arming
from debussy.card.births import Learn, RoutineRun
from debussy.card.board import Board as Boards
from debussy.card.board import Posting, Routine, Rules, checked_id
from debussy.card.homes import Homes
from debussy.card.model import CardEntry, GitHub
from debussy.card.pass_ import Pass
from debussy.card.record import Record
from debussy.card.store import CardStore
from debussy.card.views import Arm, Ask, Born, CardView, NewCard, NewRequest, Pulled
from debussy.card.writing import Writing
from debussy.cycle import Cycles, Facts
from debussy.journal import Entry, Journal
from debussy.kernel.caller import Caller, engine
from debussy.kernel.errors import DomainError, Kind, invalid, not_found, refused
from debussy.kernel.media import Media
from debussy.session import Attachment


class Creation:
    def __init__(
        self,
        store: CardStore,
        lock: Any,
        journals: Journal,
        media: Media,
        reading: rd.Reading,
        activity: Activity,
        boards: Boards,
        agents: Assignments,
        pass_: Pass,
        gh: GitHub,
        homes: Homes,
        arming: Arming,
        record: Record,
        writing: Writing,
        *,
        cycle_for: Callable[[str], Cycles],
        clock: Callable[[], str],
    ):
        """The objects `Cards` holds. Read first, with the lock released: `gh`, the pull request a card is armed from, `arming`, the issues of a group,
        `homes`, the card and the Director of the caller's session, `activity`, what the cards a request has reviewed cost, `agents`, a learning's brief and a tuning. Inside the birth's transaction:
        `record`, the links it is born with, `writing`, what is asked for its next step, `media`, its files. Once it is written: `pass_`,
        which starts its handler."""
        self._store, self._lock, self._journals, self._media, self._reading = store, lock, journals, media, reading
        self._activity = activity
        self._boards, self._agents, self._pass, self._gh, self._homes = boards, agents, pass_, gh, homes
        self._arming, self._record, self._writing, self._cycle_for, self._clock = arming, record, writing, cycle_for, clock
        self._births: dict[type, Callable[[Any, Caller], bi.Newborn]] = {
            NewCard: self._plain,
            Arm: self._armed,
            Pulled: self._pulled,
            Learn: self._learning,
            NewRequest: self._requested,
            RoutineRun: self._of_routine,
        }

    def card(self, birth: Born[Any], caller: Caller) -> CardView:
        """The card of `birth`, already permitted: what its kind reads first, the lock released, and the entry its rule makes of it (`_births`: it
        refuses, or hands a `Newborn`); in ONE transaction the card written on its board, of its type, at its birth state, its files kept and
        its journal opened (`_born`); then, the lock released, its handler started, if its type gives one (`_hand`)."""
        return self._add(self._births[type(birth)](birth, caller), caller)

    def tunable(self, board: str, type: str) -> Posting:
        """The post of the handler of `board`'s card type `type` (empty: the board's first) when it offers a tuning; else INVALID `NOT_TUNABLE`."""
        post = self._boards.rules(board).cards.handler(type.strip()) if board.strip() else None
        if post is None or not post.tunable:
            raise invalid("NOT_TUNABLE", f"le type {type or 'par défaut'} du board {board or '(aucun)'} n'offre pas de réglage")
        return post

    def _plain(self, req: NewCard, caller: Caller) -> bi.Newborn:
        """Read first for a card created by hand: when it asks a tuning, that its type exposes it (NOT_TUNABLE), before anything is written."""
        tuned = self._agents.tuning(self.tunable(req.board, req.type).role, req.tuning) if req.tuning else None
        return bi.plain(req, caller, tuned)

    def _armed(self, req: Arm, caller: Caller) -> bi.Newborn:
        """Read first for a card armed from an issue: its board's group and that group's issues, on GitHub now (`Arming._issues`); asked by
        a routine's card, what its routine lets it arm first (`births.picking`). One arming a card, one card an issue, are judged in
        the transaction (`_born`)."""
        if by := self._chooser(caller):
            req = bi.picking(req, by)
        board = checked_id(req.board)
        return bi.armed(req, board, *self._arming._issues(board, req.group, fresh=True), caller, by)

    def _pulled(self, req: Pulled, caller: Caller) -> bi.Newborn:
        """Read first for a card armed from a pull request: the address read into one of the board's repositories, then the pull request on
        GitHub now (`fresh`), the lock released. NOT_FOUND `PULL` when GitHub does not know it; ARMED is judged in the transaction (`_born`)."""
        if by := self._chooser(caller):
            raise refused("ROUTINE_ARMS", f"la carte d'une routine ({by.routine}) n'arme pas depuis une PR")
        board = checked_id(req.board)
        repo_id, repository, number = bi.located(req.pull, [(r.id, r.repository) for r in self._boards.repositories(board)])
        url = d.pull_url(d.pull_ref(repository, number))
        if (found := self._gh.pull(url, True)) is None:
            raise not_found("PULL", f"GitHub ne connaît pas la PR {d.pull_ref(repository, number)}")
        return bi.pulled(req, board, (repo_id, repository), number, found, caller)

    def _learning(self, req: Learn, caller: Caller) -> bi.Newborn:
        """Read first for a learning: the instance's own board (NO_SELF_BOARD), the brief Agent composes from the assignments chosen
        (its refusals pass as they are: UNKNOWN, NOTHING) and the agent's name. A card of that agent's learning still open is refused
        in the transaction (LEARNING, `_born`)."""
        board = self._self_board("un apprentissage")
        brief = self._agents.trace.learning_brief(req.agent, req.learning)
        return bi.learning(req, board, brief, self._agents.agent_names([req.agent])[req.agent], caller)

    def _requested(self, req: NewRequest, caller: Caller) -> bi.Newborn:
        """Read first for a request for an evolution: the instance's own board (NO_SELF_BOARD), that the place it is asked from
        exists (ORIGIN) and, when its last cards are to be reviewed, what they were."""
        kind, ref = bi.origin(req)
        board = self._self_board("une demande d'évolution")
        self._origin_exists(kind, ref, req.asked_from)
        return bi.requested(req, board, caller, self._review(ref, req.last) if req.last else None)

    def _review(self, board: str, last: int) -> bi.Review:
        """The `last` cards of `board` that ended, archived ones too, the latest ended first; their costs alone are read."""
        cycles = self._cycle_for(board)
        with self._lock:
            found = self._store.listed(board=board, archived=None)
        ended = self._reading.ended(found, cycles)
        latest = sorted((c for c in found if c.id in ended), key=lambda c: (ended[c.id], c.id), reverse=True)[:last]
        costs = self._activity.costs(latest)
        cards = [
            bi.Ended(
                c.id,
                c.title,
                c.type or cycles.cards.types[0].id,
                cycles.cards.outcome(c.state),
                rd.state_label(cycles, c),
                c.created_at,
                ended[c.id],
                costs[c.id],
            )
            for c in latest
        ]
        return bi.Review(board, self._reading.board_names([board]).get(board, board), cards)

    def _of_routine(self, req: RoutineRun, caller: Caller) -> bi.Newborn:
        """Read first for a routine's card opened now: the routine its board declares under that id (ROUTINE)."""
        board = checked_id(req.board)
        r = self._declared(self._boards.rules(board), req.routine)
        if r.arms and caller.kind == "session":
            raise refused("DIRECTOR", f"la routine {r.id} arme des issues : seul le Directeur la lance")
        return bi.of_routine(board, r, caller)

    def _self_board(self, what: str) -> str:
        """The instance's own board, or refused (NO_SELF_BOARD) when it has none: what a learning and a request share."""
        if not (board := self._boards.own()):
            raise refused(
                "NO_SELF_BOARD",
                f"l'instance n'a pas de board self : {what} est une carte de ce board ; "
                "déclarez `self = true` dans le `boards/<id>.toml` d'un board",
            )
        return board

    def _origin_exists(self, kind: str, ref: str, text: str) -> None:
        """The place a request is asked from exists, as the brick that knows it says (a card, a board, an agent): else NOT_FOUND (ORIGIN)."""
        if kind == "board":
            try:
                self._boards.get(ref)
            except DomainError as e:
                if e.kind != Kind.NOT_FOUND:
                    raise
                found = False
            else:
                found = True
        elif kind == "agent":
            found = self._agents.known(ref)
        elif kind == "card":
            with self._lock:
                found = self._store.card(int(ref)) is not None
        else:
            found = True
        if not found:
            raise not_found("ORIGIN", f"origine {text!r} : {kind} {ref} n'existe pas")

    def _chooser(self, caller: Caller) -> bi.Chooser | None:
        """The card a routine opened that `caller`'s session works for, which arms only as its routine says (card 670); None for every
        other caller, the sessions of a card a routine's card armed among them. A sub-card stands for its parent card: splitting is no
        way past the rule."""
        c = self._homes.card(caller)
        with self._lock:
            while c is not None and not c.routine and c.parent:
                c = self._store.card(c.parent)
        if c is None or not c.routine or c.picked_by:
            return None
        declared = next((r for r in self._boards.rules(c.board).routines if r.id == c.routine), None)
        return bi.Chooser(c.id, c.board, c.routine, declared)

    def _learning_open(self, agent: str) -> int:
        """The number of a card not archived that makes `agent` learn and has not ended (see `Reading.is_open`), 0 when none; inside the caller's
        transaction."""
        return next((c.id for c in self._store.learning(agent) if self._reading.is_open(c)), 0)

    def _add(self, new: bi.Newborn, caller: Caller) -> CardView:
        """`new` written as a new card, in one transaction (`_born`); then its handler is started, if its type gives one: the tail
        every birth shares, `Cards.create`'s and the pass's (a routine's card it opens by itself). Its Director is born with it
        (`d.born_director`)."""
        home = self._homes.director(caller)  # read before the lock: the home reads the sessions
        with self._lock, self._store.transaction():
            mother = self._store.card(new.parent) if new.parent else None  # unknown: `_born` refuses it
            director = d.born_director(caller, home, mother.director if mother else None, new.entry.routine, new.entry.director)
            entry = replace(new.entry, director=director)
            c, cycles = self._born(
                entry,
                new.type,
                caller,
                new.ask,
                provisional=new.provisional,
                files=new.files,
                warning=new.warning,
                branch=new.branch,
                enter=new.state,
                blocked_by=new.blocked_by,
                parent=new.parent,
                why=new.why,
            )
        if cycles is not None:
            self._hand(c, self._boards.rules(c.board), cycles, caller)
        if new.parent and mother:  # its handler is told; the sub-card's own first message gives it its parent card
            _, (card, text) = d.linked_told(c, None, mother)
            self._pass.tells(card, text, caller)
        return self._reading.card(c, self._reading.names([caller, *rd.parties([c])]))

    def _born(
        self,
        c: CardEntry,
        type: str,
        caller: Caller,
        ask: Ask | None = None,
        provisional: bool = False,
        files: Sequence[Attachment] = (),
        warning: str = "",
        branch: tuple[str, str, str] | None = None,
        enter: str = "",
        blocked_by: Sequence[int] = (),
        parent: int = 0,
        why: str = "",
    ) -> tuple[CardEntry, Cycles | None]:
        """`c` written as a new card, inside the caller's transaction: on a board, of a type it declares (the one named, else its first),
        born at the state its type is born in (another is refused); `parent`: the card it is born a sub-card of, the link held to the rules of `Record.attachable`; armed from an issue or a pull request, refused if it armed a card not archived; armed by a routine's card (`picked_by`), refused if that card armed one already or the issue ever had a card (card 670). `branch`: the repository, head and base it declares at birth; `blocked_by`: the cards that block it, each link held to `Record.link`.
        The journal says who created it (its title or its routine) and its first state, then what is asked for its next
        step (`ask`: refused, no card is born). `provisional`: its title is derived from its brief. `files`: kept in its media, as Session keeps those of a message, and named on the card (ADR 0080). Its board's cycles, for the handler the caller starts once the transaction is kept."""
        cycles = None
        if c.picked_by and (first := self._store.picked(c.picked_by)):
            raise refused("ARMED_ONCE", f"la carte {c.picked_by} a déjà armé une issue : la carte {first}")
        if c.picked_by and (had := self._store.issued([c.issue]).get(c.issue)):
            raise refused("ALREADY_CARDED", f"l'issue {c.issue} a déjà eu sa carte : {had}")
        if c.issue and (other := self._store.armed([c.issue]).get(c.issue)):
            raise refused("ARMED", f"l'issue {c.issue} a déjà sa carte : {other}")
        if c.pull and (other := self._store.armed([c.pull], by="pull").get(c.pull)):
            raise refused("ARMED", f"la PR {c.pull} a déjà sa carte : {other}")
        if c.pull and (other := self._arming._pull_held(c.pull)):
            raise refused(
                "HELD",
                f"la PR {c.pull} est tenue par la carte {other}, qui l'a déposée en artefact « pr » : deux handlers sur une branche se marchent dessus",
            )
        if c.learns and (other := self._learning_open(c.learns)):
            raise refused("LEARNING", f"une carte d'apprentissage de cet agent est ouverte : la carte {other}")
        if c.board:
            cycles = self._cycle_for(c.board)
            t = cycles.cards.type(type.strip())
            if c.state and c.state != t.birth:
                raise invalid("STATE", f"une carte « {t.label} » du board {c.board} naît à {t.birth}, pas à {c.state}")
            if enter and enter != t.birth and enter not in (b.state for b in t.births):
                allowed = ", ".join(b.state for b in t.births)
                raise invalid(
                    "STATE", f"une carte « {t.label} » du board {c.board} se reprend à l'un de ces états : {allowed} (pas {enter!r})"
                )
            c = replace(c, state=enter or t.birth, type=t.id)
        at = self._clock()
        c = self._store.add_card(replace(c, created_at=at, updated_at=at, state_at=at if c.state else ""))
        linked = [b for b in blocked_by if self._record.link(c, b, caller, at)]
        if files:
            kept = [self._media.write(c.id, f.name, f.data) for f in files]
            self._store.keep_files(c.id, kept)
            c = replace(c, brief_files="\n".join(kept))
        said = f"née de la routine {c.routine}" if c.routine else c.title
        data = {"provisional": "true"} if provisional else {}
        if c.asked_from:
            data["asked_from"] = c.asked_from
        if why:
            data["why"] = why
        self._journals.write(Entry(d.owner(c.id), at, caller, "created", said, data=data))
        if c.state:
            chosen = {"chosen": next(b.label for b in t.births if b.state == c.state)} if enter and enter != t.birth else {}
            self._journals.write(Entry(d.owner(c.id), at, caller, "state", c.state, state=c.state, data=chosen))
        if parent:  # its links of block are posed: a loop through them is found
            self._record.attachable(c, parent)
            self._store.set_parent(c.id, parent, at)
            c = replace(c, parent=parent)
            self._pass.untold(self._reading.need(str(parent)))
            data = {"card": str(parent), "from": ""}
            self._journals.write(Entry(d.owner(c.id), at, caller, "parent", f"sous-carte de la carte {parent}", state=c.state, data=data))
        for other in linked:
            data = {"card": str(other), "on": "yes"}
            self._journals.write(Entry(d.owner(c.id), at, caller, "block", f"attend la carte {other}", state=c.state, data=data))
        if branch is not None:  # a card that takes up a pull request declares its head and base: its diff shows the pull request at birth
            self._journals.write(j.branch_declared(c.id, at, caller, *branch, c.state))
        if warning:  # what the harness of its tuning does not hold: the core says it, not the Director
            self._journals.write(Entry(d.owner(c.id), at, engine("tuning"), "comment", warning, state=c.state))
        if ask is not None:
            self._writing.demand(c, ask, caller, self._journals.write)
        return c, cycles

    @staticmethod
    def _declared(rules: Rules, id: str) -> Routine:
        """The routine the board declares under `id`, or refused."""
        if (r := next((x for x in rules.routines if x.id == id), None)) is None:
            known = ", ".join(x.id for x in rules.routines) or "aucune"
            raise not_found("ROUTINE", f"le board n'a pas de routine {id!r} : {known}")
        return r

    def _hand(self, c: CardEntry, rules: Rules, cycles: Cycles, caller: Caller) -> None:
        """The handler of a new card born, an agent the card owns, if its board's rules give one, and its first session started on
        its brief; with the lock released, once the card is written. A refusal (the pause) leaves it without a session: the first
        message told to it starts it (`tell`). A type that gives no handler asks for no line."""
        if cycles.cards.type_of(Facts(type=c.type)).handler is None:  # read, not drawn: `start` draws its agent
            return
        turns, _ = self._pass.line(c.board, cycles)
        if c.id in turns.starts:
            self._pass.start(c, rules, caller)
