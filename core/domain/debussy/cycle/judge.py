"""judge: a cycle and its judgement, pure (`Cycle`): the states of a board's cards, in order, the one a card is born in,
its end states, its types and their paths, its graph (`workflow`, its `Edge`s). It judges a card on its facts (`model.Facts`):
which state it may enter and why not, which decisions it awaits and may be given, which line its journal takes and which lines wait for
an answer, which demand it may be given, which type it may take."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from typing import Literal, NamedTuple

from debussy.artifact import ArtifactType
from debussy.cycle.model import (
    DIRECTOR_ONLY,
    OFF,
    OTHERS,
    SESSION_ONLY,
    Blocked,
    Blocker,
    CardType,
    Child,
    ChildrenDecided,
    ChildrenEnded,
    Condition,
    Decided,
    Decision,
    Demanded,
    Deposited,
    Facts,
    JournalKind,
    Option,
    State,
    Tested,
    Waiting,
    Wanted,
    brief,
    green,
    holds,
    lacking,
    may_write,
    pieces,
)
from debussy.kernel.errors import DomainError, invalid, not_found, refused


class ArtifactGate(NamedTuple):
    """A gate of a type's path that asks one of its artifacts (`Cycle._gated`): the state and its label, and by what."""

    state: str
    label: str
    by: Literal[
        "deposit", "verdict", "demand"
    ]  # deposit: `when = { artifact }`; verdict: `when = { decision }` taken on it; demand: `demandable`
    decision: str = ""
    decision_label: str = ""


class Owed(NamedTuple):
    """A piece the handler must deposit: its label, whether it was deposited before the last answer (`stale`), else absent, and, for a
    piece deposited before a verdict sent back, that verdict's option (`verdict`)."""

    label: str
    stale: bool
    verdict: str = ""
    awaits: str = ""
    after: int = 0
    type: str = ""
    feedback: int = 0  # the Director's comments on its last deposit (0: it predates the answers, or is absent)

    @property
    def words(self) -> str:
        """What the handler is told to do about it: deposit it, or deposit it again."""
        if self.verdict:
            return f"redéposer « {self.label} » (antérieur au verdict « {self.verdict} »)"
        if self.feedback:
            return f"redéposer « {self.label} » (antérieur aux retours du Directeur)"
        return f"redéposer « {self.label} » (antérieur aux réponses)" if self.stale else f"déposer « {self.label} »"


def _asks_answers(t: CardType, type: str) -> bool:
    """Whether a type of artifact is answered by the Director: its own answers never make it older than them (it is the answered piece)."""
    a = t.artifact(type)
    return a is not None and a.answered


HANDS = {"handler": "le handler", "director": "le Directeur"}


@dataclass(frozen=True)
class Reason:
    """Why a decision asked is not yet receivable: its `kind` (in the fixed order of the foot and the rail), who holds it (`who`) and
    what it takes in words (`what`); for a piece, its `type` and `label`; `count`: the Director's answers it predates (0: the answers'
    own date); `line`: the place of the line that waits (0: a questionnaire)."""

    kind: Literal["missing", "stale", "question", "talk"]
    who: Literal["handler", "director"]
    what: str
    type: str = ""
    label: str = ""
    count: int = 0
    line: int = 0


@dataclass(frozen=True)
class Hold:
    """What keeps a gate shut in one hand: `who` holds it (`handler`, `children`, `blockers` or `director`), `what` it takes in words, and for a
    deposit the `briefs` of what the artifacts must hold."""

    who: str
    what: str
    briefs: tuple[str, ...] = ()


@dataclass(frozen=True)
class Need:
    """One condition of a state's entry, read without a card (`Cycle.entry`): its `kind` (`artifact`, `decision`, `demanded`, `children`,
    `blockers`, `tested`), its `label` as the file writes it (an artifact's or a decision's; empty for the other kinds), whose `hand` it is
    (`director`, `handler`, `children`, `blockers`) and, for `demanded`, the labels of the types the Director may demand (`demandable`). `form`: the
    form of the artifact an `artifact` takes (`forms`: of each `demandable`, in order), what the console draws as the icon of a piece; `id`, `ids`, `judges` and
    `options` say the file's ids and, for a decision, what it judges and what it offers, which the console writes beside the line of the file that asks them."""

    kind: str
    label: str
    hand: str
    demandable: tuple[str, ...] = ()
    form: str = ""
    forms: tuple[str, ...] = ()
    id: str = ""
    ids: tuple[str, ...] = ()
    judges: tuple[str, ...] = ()
    options: tuple[tuple[str, bool], ...] = ()


class Verdict(NamedTuple):
    """Where the Director's verdict opens a state of a type's path (`Cycle.verdicts`): the `state`, the `decision` its entry asks and its
    `label`; `same_as` is empty when this gate is the first on the path to ask it, else the state whose gate it asks again."""

    state: str
    decision: str
    label: str
    same_as: str = ""


class Owes(NamedTuple):
    """What a card born at a state still owes (`Cycle.births`): the `decision` (its id and `label`) a state it skips would have given it, and
    the earlier state (`gate`, its `gate_label`) whose entry asks it, which the card must pass to come back to it."""

    decision: str
    label: str
    gate: str
    gate_label: str


class Birth(NamedTuple):
    """A state a card of a type may be born at (`Cycle.births`) and what it then still owes."""

    state: str
    label: str
    owes: tuple[Owes, ...] = ()


@dataclass(frozen=True)
class Gate:
    """The entry into `state` for a card, judged: no `holds`, it is open; else one `Hold` per hand that keeps it shut."""

    state: State
    holds: tuple[Hold, ...] = ()


@dataclass(frozen=True)
class Edge:
    """A `from` of the board's graph (`Cycle.workflow`): a card may go `source` → `target`; `types`: the card types that may; `back`:
    it goes back in the declaration order."""

    source: str
    target: str
    types: tuple[str, ...]
    back: bool


@dataclass(frozen=True)
class Cycle:
    """The life cycle of a board's cards (`Definition.cards`): its states, in order, the one a card is born in, those where it is done
    (its end states, `State.end`), and its card types (what a card of each carries, and its path; none: the board takes no card). Its
    rules judge a card on its facts: where a new card of a type is born (`birth`), which state it may enter (`admit`, `moves`; a stray,
    off its type's path, may enter any of it), which type it may take (`retype`, `retypes`), the decisions it awaits and may be given
    (`awaited`, `allow`), the kinds of line its journal takes (`writable`, `allow_write`) and the lines of it that wait for an answer
    (`waiting`)."""

    name: str
    states: tuple[State, ...]
    start: str
    types: tuple[CardType, ...] = ()
    parent: str = ""
    # `_candidates` per (type, state): a pure function of the definition, worked out once and not per card.
    _candidate_cache: dict[tuple[str, str], tuple[Decision, ...]] = field(default_factory=dict, init=False, repr=False, compare=False)

    def state(self, id: str) -> State | None:
        return next((s for s in self.states if s.id == id), None)

    def type(self, id: str) -> CardType | None:
        """A card type by its id; "" is the first, the default (None when the board declares none)."""
        if not id:
            return self.types[0] if self.types else None
        return next((t for t in self.types if t.id == id), None)

    def type_of(self, f: Facts) -> CardType:
        """A card's type: its own, or `OFF` when the board no longer declares it (the card moves by the board alone)."""
        return self.type(f.type) or OFF

    def post(self, t: CardType) -> str:
        """What a person reads of the post of a type's handler (ADR 0042, D3): a card type's Handler."""
        return f"Handler des cartes « {t.label} »"

    def birth(self, t: CardType) -> str:
        """Where a new card of type `t` is born: the board's first state if it is on its path, its path's first otherwise."""
        return self.start if not t.states or self.start in t.states else t.states[0]

    def on_path(self, t: CardType, state: str) -> bool:
        """Whether `state` is a state of the board on the path of `t` (every state, for a card off its type)."""
        return self.state(state) is not None and (not t.states or state in t.states)

    def sources(self, t: CardType, s: State) -> tuple[str, ...] | None:
        """Whence a card of type `t` may enter `s`: its type's `from` for it, else the board's kept to its path; None: from anywhere."""
        own = dict(t.sources)
        if s.id in own:
            return own[s.id]
        return None if s.sources is None else tuple(x for x in s.sources if not t.states or x in t.states)

    def staged(self, t: CardType) -> tuple[ArtifactType, ...]:
        """The artifacts of type `t` filed by stage, unless its board files them (`group`): a type with no `group` goes to the stage
        where it is deposited, the state of its path that comes before the one whose entry asks for it (a deposit, or a decision taken
        on it), under that state's label, in the order of the path, before the types the board files. A type no entry asks for goes
        last, under « Autres artefacts »; when no entry asks for any, nothing is staged and the board's order stays."""
        path = [s for s in self.states if self.on_path(t, s.id)]
        ids = [s.id for s in path]
        gated = self._gated(t)

        def stage(a: ArtifactType) -> int | None:
            i = next((ids.index(g.state) for g in gated[a.id] if g.by != "demand"), None)
            return None if i is None else max(i - 1, 0)

        at = {a.id: stage(a) for a in t.artifacts if not a.group}
        if all(i is None for i in at.values()):
            return t.artifacts
        filed = [a if a.group else replace(a, group=OTHERS if at[a.id] is None else path[at[a.id] or 0].label) for a in t.artifacts]
        rank = {a.id: (0, at[a.id] or 0) if at.get(a.id) is not None else (2 if a.id in at else 1, 0) for a in t.artifacts}
        return tuple(sorted(filed, key=lambda a: rank[a.id]))

    def _gated(self, t: CardType) -> dict[str, tuple[ArtifactGate, ...]]:
        """Every artifact of `t`, by id, with the gates of `t`'s path that ask it, in the board's order (per state: its `when` in order,
        then its `demandable`); empty: nothing asks it. A decision asks the artifacts it is taken on (`Decision.on`)."""
        found: dict[str, list[ArtifactGate]] = {a.id: [] for a in t.artifacts}
        for s in (s for s in self.states if self.on_path(t, s.id)):
            for c in s.when:
                if isinstance(c, Deposited) and c.type in found:
                    found[c.type].append(ArtifactGate(s.id, s.label, "deposit"))
                elif isinstance(c, Decided) and (x := t.decision(c.decision)) is not None:
                    for a in (a for a in x.on if a in found):
                        found[a].append(ArtifactGate(s.id, s.label, "verdict", x.id, x.label))
            for a in s.demandable:
                if a in found:
                    found[a].append(ArtifactGate(s.id, s.label, "demand"))
        return {a: tuple(g) for a, g in found.items()}

    def describe(self, c: Condition) -> str:
        """A condition in words, for a person (and for the handler): `un artefact « Le cadrage »`."""
        match c:
            case Deposited(type=a):
                found = next((x for t in self.types if (x := t.artifact(a))), None)
                return f"un artefact « {found.label if found else a} »"
            case Decided(decision=x):
                dx = next((y for t in self.types if (y := t.decision(x))), None)
                return f"une décision verte « {dx.label if dx else x} »"
            case Demanded():
                return "les artefacts que le Directeur en a demandés"
            case ChildrenEnded():
                return "toutes ses sous-cartes terminées"
            case ChildrenDecided(decision=x):
                return f"toutes ses sous-cartes avec une décision verte « {self._label(x)} »"
            case Blocked(state=x):
                return f"les cartes qui la bloquent à « {self._state_label(x)} »"
            case Tested():
                return "des tests verts, mesurés depuis son entrée dans l'état"

    def _lack(self, t: CardType, c: Condition, f: Facts, to: str) -> str:
        """What a condition that does not hold asks, in words: `describe`, and for what was demanded, the artifacts still missing."""
        if isinstance(c, Demanded):
            labels = ", ".join(f"« {a.label} »" for x in lacking(t, f, to) if (a := t.artifact(x)) is not None)
            return f"les artefacts demandés : {labels}"
        if isinstance(c, ChildrenEnded):
            at_work = ", ".join(str(n) for n in f._children_at_work)
            return f"que toutes ses sous-cartes soient terminées : {at_work} {'est' if ',' not in at_work else 'sont'} en cours"
        if isinstance(c, ChildrenDecided):
            lacks = ", ".join(str(n) for n in f._children_undecided(c.decision))
            return f"que toutes ses sous-cartes aient une décision verte « {self._label(c.decision)} » : {lacks} {'ne l' + chr(39) + 'ont pas' if ',' in lacks else 'ne l' + chr(39) + 'a pas'}"
        if isinstance(c, Blocked):
            named = self._state_label(c.state)
            return f"que les cartes qui la bloquent soient à « {named} » : {f._blockers_short_of(c.state)}"
        return self.describe(c)

    def _state_label(self, id: str) -> str:
        s = self.state(id)
        return s.label if s else id

    def blockers(self, cards: Sequence[tuple[int, str, bool]]) -> tuple[Blocker, ...]:
        """The cards that block a card as their board reads them, from each one's number, state and whether it is archived."""
        ids = [s.id for s in self.states]
        out = []
        for n, state, archived in cards:
            end = self.outcome(state)
            upto = ids.index(state) + 1 if state in ids else 0
            reached = ids if end == "success" else [] if end == "failure" else ids[:upto]
            out.append(Blocker(n, self._state_label(state), tuple(reached), archived or end == "failure"))
        return tuple(out)

    def _label(self, decision: str) -> str:
        """The label of a decision, by its id, in the first type that declares it."""
        dx = next((y for t in self.types if (y := t.decision(decision))), None)
        return dx.label if dx else decision

    def children(self, kids: Sequence[tuple[int, Facts]]) -> tuple[Child, ...]:
        """The sub-cards as their parent's board reads them, from each one's number and facts: its outcome, and the decisions its type
        declares that are not green and fresh. A type the board no longer declares declares none (the sub-card counts as framed)."""
        out = []
        for n, f in kids:
            t = self.type(f.type)
            out.append(Child(n, self.outcome(f.state), tuple(x.id for x in t.decisions if not green(x, f)) if t else (), f.state))
        return tuple(out)

    def _briefs(self, t: CardType, c: Condition, f: Facts, to: str) -> list[str]:
        """What the artifact types a failed condition asks must hold, a line each (`brief`), for those that have a description."""
        match c:
            case Deposited(type=a):
                asked = [a]
            case Demanded():
                asked = list(lacking(t, f, to))
            case _:
                asked = []
        return [b for x in asked if (y := t.artifact(x)) is not None and (b := brief(y))]

    def workflow(self) -> tuple[dict[str, int], tuple[Edge, ...]]:
        """The states as a graph, for a person to read: each state's rank (its column, the longest way to it along the `from` that
        look forward in the declaration order; a state nothing leads to stands one past the one declared before it) and the edges,
        each with the card types that may take it (the board's `from` and those a type gives its own). A `from` that looks back
        (a source declared at or after its target) is a `back` edge, which does not rank."""
        order = {s.id: i for i, s in enumerate(self.states)}
        found: dict[tuple[str, str], list[str]] = {}
        for s in self.states:
            for src in s.sources or ():
                found.setdefault((src, s.id), [])
            for t in self.types:
                if self.on_path(t, s.id):
                    for src in self.sources(t, s) or ():
                        types = found.setdefault((src, s.id), [])
                        if t.id not in types:
                            types.append(t.id)
        ranks: dict[str, int] = {}
        for i, s in enumerate(self.states):
            ahead = [ranks[a] + 1 for (a, b) in found if b == s.id and order[a] < i]
            ranks[s.id] = max(ahead) if ahead else ranks[self.states[i - 1].id] + 1 if i else 0
        return ranks, tuple(Edge(a, b, tuple(types), order[a] >= order[b]) for (a, b), types in found.items())

    def admit(self, f: Facts, to: str) -> None:
        """A card with these facts may enter `to`, or the refusal says why: `to` is not a state of the board, the card may not come
        from where it is, or what it takes to enter does not hold."""
        s = self.state(to)
        if s is None:
            raise invalid("STATE", f"le board « {self.name} » n'a pas d'état {to!r} : {', '.join(x.id for x in self.states)}")
        t = self.type_of(f)
        if not self.on_path(t, to):
            raise refused("PATH", f"une carte « {t.label} » ne passe pas par {to} : son chemin est {' → '.join(t.states)}")
        if why := self._whence(t, f.state, s):
            raise refused("FROM", why)
        if why := self._outside(f, s):
            raise refused("BOUNDS", why)
        if failed := [c for c in s.when if not holds(t, c, f, to)]:
            why = f"pour entrer dans {to}, il faut {' et '.join(self._lack(t, c, f, to) for c in failed)}"
            briefs = [b for c in failed for b in self._briefs(t, c, f, to)]
            raise refused("CONDITION", "\n".join([why, *briefs]))

    def _bounds(self, f: Facts) -> tuple[State, State] | None:
        """The least and the most advanced states, in the board's order, of the sub-cards at work (card 573): the states a mother may
        stand in. None: no sub-card at work, or none at a state of the board. An end state is no bound: it is never one of a card at work."""
        rank = {s.id: i for i, s in enumerate(self.states) if not s.end}
        at = [rank[k.state] for k in f.children if not k.outcome and k.state in rank]
        return (self.states[min(at)], self.states[max(at)]) if at else None

    def _clamp(self, f: Facts) -> str:
        """Where a mother outside the bounds of her sub-cards at work is brought back (card 573): the bound she has crossed, or empty. Empty
        too when she is at an end or at a state the board does not declare, when she has no bounds, and when that bound is not on the path of
        her type: a mother that cannot stand there stays where she is, not a stray."""
        at, b = self.state(f.state), self._bounds(f)
        if at is None or at.end or b is None:
            return ""
        ids = [s.id for s in self.states]
        low, high = b
        i = ids.index(at.id)
        to = low if i < ids.index(low.id) else high if i > ids.index(high.id) else None
        return to.id if to is not None and self.on_path(self.type_of(f), to.id) else ""

    def _outside(self, f: Facts, to: State) -> str:
        """Why a mother may not enter `to`: it is not an end and lies outside the bounds of her sub-cards at work (empty: she may)."""
        b = self._bounds(f)
        if b is None or to.end:
            return ""
        low, high = b
        ids = [s.id for s in self.states]
        if ids.index(low.id) <= ids.index(to.id) <= ids.index(high.id):
            return ""

        def at(s: State) -> str:
            return ", ".join(str(k.number) for k in f.children if not k.outcome and k.state == s.id)

        return f"la carte mère reste entre {low.id} ({at(low)}) et {high.id} ({at(high)}), où sont ses sous-cartes au travail : pas {to.id}"

    def gates(self, f: Facts) -> tuple[Gate, ...]:
        """The gate of each state ahead of the card, in the board's order: a state on its type's path, other than its own, that its
        `from` lets it enter (a stray sees its whole path). Each says who holds it shut and what is missing; `admit` refuses the same
        entries, and for the same reasons."""
        t = self.type_of(f)
        found: list[Gate] = []
        for s in self._ahead(t, f.state):
            by: dict[str, Hold] = {}
            for c in s.when:
                if not holds(t, c, f, s.id):
                    h = self._hold(t, c, f, s.id)
                    o = by.get(h.who)
                    by[h.who] = h if o is None else Hold(h.who, f"{o.what}, {h.what}", (*o.briefs, *h.briefs))
            found.append(Gate(s, tuple(by.values())))
        return tuple(found)

    def _ahead(self, t: CardType, state: str) -> tuple[State, ...]:
        """The states ahead of a card of type `t` at `state`, in the board's order: on the path of `t`, other than `state`, that its `from`
        lets it enter in one step (a stray sees its whole path)."""
        return tuple(s for s in self.states if s.id != state and self.on_path(t, s.id) and not self._whence(t, state, s))

    @staticmethod
    def _reads_children(s: State) -> bool:
        """Whether the `when` of `s` reads the sub-cards (`ChildrenEnded`, `ChildrenDecided`): what a reunion is."""
        return any(isinstance(c, ChildrenEnded | ChildrenDecided) for c in s.when)

    def reunites(self, t: CardType, state: str) -> bool:
        """Whether a card of type `t` at `state` has ahead of it a gate that reads its sub-cards, open or not: where a mother is reunited
        (ADR 0069, card 418). `reunion` reads the same states on a card."""
        return any(self._reads_children(s) for s in self._ahead(t, state))

    def reunion(self, f: Facts) -> tuple[State, ...]:
        """The states ahead of the card whose gate is open and whose `when` reads the cards linked to it: its sub-cards (`ChildrenEnded`,
        `ChildrenDecided`; ADR 0069, D7 bis), or the cards that block it, when some do (`Blocked`, card 641). Read on `gates`, the one
        reading (ADR 0108, D4)."""
        return tuple(
            g.state
            for g in self.gates(f)
            if not g.holds and (self._reads_children(g.state) or (f.blockers and any(isinstance(c, Blocked) for c in g.state.when)))
        )

    def blocked(self, f: Facts) -> bool:
        """Whether the gate of the next state of its path is held by its blockers alone, none of them lost: the card waits (card 641)."""
        t = self.type_of(f)
        path = [s.id for s in self.states if self.on_path(t, s.id)]
        if f.state not in path[:-1]:
            return False
        after = path[path.index(f.state) + 1]
        held = next((g.holds for g in self.gates(f) if g.state.id == after), ())
        return bool(held) and all(h.who == "blockers" for h in held) and not self.lost(f)

    def lost(self, f: Facts) -> tuple[int, ...]:
        """The cards that block it which a gate ahead of it asks to reach a state they will not: gone before it (card 641)."""
        asked = {c.state for g in self.gates(f) for c in g.state.when if isinstance(c, Blocked)}
        return tuple(b.number for b in f.blockers if b.gone and asked.difference(b.reached))

    def waits(self, f: Facts) -> tuple[Blocker, ...]:
        """The cards that block it and are short of what a state ahead on its path asks of them: what a screen says it waits for (card
        641). Every later state counts, not only those one step away."""
        asked = self._blocking(f)
        return tuple(b for b in f.blockers if asked.difference(b.reached))

    def arrived(self, f: Facts) -> tuple[int, ...]:
        """The cards blocking it that are where its path asks them to be, at any state of it; on a path that asks nothing of them,
        those at a success end (card 641)."""
        asked = self._blocking(f, ahead=False)
        every = {s.id for s in self.states}
        return tuple(b.number for b in f.blockers if not b.gone and (asked or every) <= set(b.reached))

    def _frees(self, f: Facts) -> frozenset[str]:
        """The states the card reaches on the verdicts it awaits alone, in the board's order: from the gate that asks one, up to the
        next gate of its path that asks another verdict (card 641). So a framing's Go frees nothing a validation still keeps."""
        t = self.type_of(f)
        ids = [s.id for s in self.states]
        verdicts = self.verdicts(t)
        found: set[str] = set()
        for x in self.awaited(f):
            gates = [
                ids.index(v.state) for v in verdicts if v.decision == x.id and f.state in ids and ids.index(v.state) > ids.index(f.state)
            ]
            if not gates:
                continue
            gate = min(gates)
            later = [ids.index(v.state) for v in verdicts if v.decision != x.id and not v.same_as and ids.index(v.state) > gate]
            found.update(ids[gate : min(later, default=len(ids))])
        return frozenset(found)

    def unblocks(self, f: Facts, other: Facts, card: int) -> tuple[int, ...] | None:
        """What the verdict awaited by the card `card` (facts `f`) does to `other`, a card it blocks: None when it frees nothing of it,
        else the other cards `other` still waits for."""
        asked = self._blocking(other)
        mine = next((b for b in other.blockers if b.number == card), None)
        if mine is None or mine.gone or not (short := asked.difference(mine.reached)) or not short <= self._frees(f):
            return None
        return tuple(b.number for b in self.waits(other) if b.number != card)

    def _blocking(self, f: Facts, *, ahead: bool = True) -> set[str]:
        """The states the `blockers` conditions of the card's path, those `ahead` of it or all, ask of the cards that block it."""
        t = self.type_of(f)
        ids = [s.id for s in self.states]
        after = self.states[ids.index(f.state) + 1 :] if f.state in ids else ()
        if not ahead:
            after = self.states
        return {c.state for s in after if self.on_path(t, s.id) for c in s.when if isinstance(c, Blocked)}

    def entry(self, state: str) -> tuple[Need, ...]:
        """What it takes to enter `state`, one `Need` per condition, in the file's words and without a card (none for an unknown
        state or one with no condition). The hand is `_hand`'s, the one rule `_hold` refines for a card."""
        s = self.state(state)
        if s is None:
            return ()

        def label(kind: str, id: str) -> str:
            found = next((x for t in self.types if (x := t.artifact(id) if kind == "artifact" else t.decision(id))), None)
            return found.label if found else id

        def form(id: str) -> str:
            return next((x.form for t in self.types if (x := t.artifact(id))), "")

        def need(c: Condition) -> Need:
            match c:
                case Deposited(type=a):
                    return Need("artifact", label("artifact", a), self._hand(c), form=form(a), id=a)
                case Decided(decision=x):
                    d = next((d for t in self.types if (d := t.decision(x))), None)
                    return Need(
                        "decision",
                        label("decision", x),
                        self._hand(c),
                        id=x,
                        judges=tuple(label("artifact", a) for a in d.on) if d else (),
                        options=tuple((o.label, o.green) for o in d.options) if d else (),
                    )
                case Demanded():
                    return Need(
                        "demanded",
                        "",
                        self._hand(c),
                        tuple(label("artifact", a) for a in s.demandable),
                        forms=tuple(form(a) for a in s.demandable),
                        ids=tuple(s.demandable),
                    )
                case ChildrenEnded() | ChildrenDecided():
                    return Need("children", "", self._hand(c))
                case Blocked(state=x):
                    return Need("blockers", self._state_label(x), self._hand(c), id=x)
                case Tested():
                    return Need("tested", "", self._hand(c))

        return tuple(need(c) for c in s.when)

    def verdicts(self, t: CardType) -> tuple[Verdict, ...]:
        """One `Verdict` per couple (state of `t`'s path, decision its entry asks), in the board's order. A gate asks again the verdict of
        another when no way from `birth(t)`, along `sources`, reaches it without crossing a gate that asks the same decision: it is then
        dominated by the first such gate it meets (the first in the board's order). Not `course`'s opener, which cuts a linear path into
        stages: this is read on the graph."""
        path = [s for s in self.states if self.on_path(t, s.id)]
        asked = {s.id: {c.decision for c in s.when if isinstance(c, Decided)} for s in path}

        def crossing(target: str, decision: str) -> list[str] | None:
            """The gates asking `decision` that every way to `target` crosses, or None when a way reaches it crossing none."""
            first = self.birth(t)
            seen, queue = {first}, [first]
            while queue:
                u = queue.pop(0)
                for s in path:
                    if s.id in seen or ((src := self.sources(t, s)) is not None and u not in src):
                        continue
                    if s.id == target:
                        return None
                    seen.add(s.id)
                    if decision not in asked[s.id]:
                        queue.append(s.id)
            return [s.id for s in path if s.id != target and s.id in seen and decision in asked[s.id]]

        found = []
        for s in path:
            for c in s.when:
                if isinstance(c, Decided) and (x := t.decision(c.decision)) is not None:
                    over = crossing(s.id, c.decision)
                    found.append(Verdict(s.id, x.id, x.label, over[0] if over else ""))
        return tuple(found)

    def _births(self, t: CardType) -> tuple[Birth, ...]:
        """The states of `t`'s path a card may be born at, which are not ends, in path order, each with what a card born there still owes.
        A decision is never reputed taken: a state skipped that asks it leaves it owed when a state a card at the birth state may come to
        asks it (`_candidates`). The state `t` is born at owes nothing: that is the path as it is."""
        path = [s for s in self.states if self.on_path(t, s.id)]
        found = []
        for i, s in enumerate(path):
            if s.end:
                continue
            owes: list[Owes] = []
            if s.id != self.birth(t):
                gates = {c.decision: g for g in reversed(path[:i]) for c in g.when if isinstance(c, Decided)}
                owes = [Owes(x.id, x.label, gates[x.id].id, gates[x.id].label) for x in self._candidates(t, s.id) if x.id in gates]
            found.append(Birth(s.id, s.label, tuple(owes)))
        return tuple(found)

    @staticmethod
    def _hand(c: Condition) -> str:
        """Whose hand a condition is by its nature, before any card: a verdict is the Director's, the sub-cards' ending theirs, all the
        rest (a deposit, a demand, a test) the handler's. The one rule `entry` shows and `_hold` refines for a card."""
        match c:
            case Decided():
                return "director"
            case ChildrenEnded() | ChildrenDecided():
                return "children"
            case Blocked():
                return "blockers"
            case _:
                return "handler"

    def _hold(self, t: CardType, c: Condition, f: Facts, to: str) -> Hold:
        """Who keeps the condition `c`, which does not hold, from letting the card into `to`, and what it takes: the Director for a
        verdict he awaits, and for the answers of a questionnaire; the handler for what it must deposit, or deposit again, and for a
        verdict taken not green (sent back, card 461); the sub-cards still at work. The one rule `gates` and `owed` read."""
        briefs = tuple(self._briefs(t, c, f, to))
        match c:
            case ChildrenEnded():
                at_work = ", ".join(str(n) for n in f._children_at_work)
                return Hold(self._hand(c), f"sous-cartes en cours : {at_work}")
            case ChildrenDecided(decision=named):
                lacks = ", ".join(str(n) for n in f._children_undecided(named))
                return Hold(self._hand(c), f"sous-cartes sans « {self._label(named)} » vert : {lacks}")
            case Decided(decision=name) if (x := t.decision(name)) is not None:
                if self._taken(t, name, f):
                    last = f.decisions[name][0]
                    o = x.option(last)
                    return Hold("handler", f"verdict « {x.label} » : {o.label if o else last}")
                if x in self.awaited(f):
                    return Hold(self._hand(c), f"verdict « {x.label} »")
                why = self._reasons(t, x, f)
                if any(r.who == DIRECTOR_ONLY for r in why):
                    return Hold(self._hand(c), ", ".join(r.what for r in why if r.who == DIRECTOR_ONLY))
                return Hold("handler", ", ".join(r.what for r in why), briefs)
            case Blocked(state=named):
                return Hold(self._hand(c), f"attend {f._blockers_short_of(named)}")
            case Tested():
                return Hold(self._hand(c), self.describe(c))
            case _:
                return Hold(self._hand(c), self._lack(t, c, f, to), briefs)

    def _due(self, t: CardType, x: Decision, f: Facts) -> list[Owed]:
        """The pieces of a decision the handler must deposit (again) before the Director is asked: absent, or deposited before the
        last answer, and those the Director demanded for a state that asks `x`, still missing."""
        found = [
            Owed(
                a.label if (a := t.artifact(p)) is not None else p,
                p in f.deposits,
                "",
                x.label,
                max(f.feedback.get(p, ()), default=f.interactive_at if p in f.deposits else 0),
                p,
                len(f.feedback.get(p, ())),
            )
            for p in pieces(t, x, f)
            if p not in f.deposits or f.feedback.get(p) or (f.deposits[p] < f.interactive_at and not _asks_answers(t, p))
        ]
        for s in self.states:
            if s.id == f.state or not self.on_path(t, s.id) or self._whence(t, f.state, s):
                continue
            if any(isinstance(c, Decided) and c.decision == x.id for c in s.when) and any(isinstance(c, Demanded) for c in s.when):
                found += [
                    Owed(a.label if (a := t.artifact(p)) is not None else p, False, "", x.label, 0, p)
                    for p in lacking(t, f, s.id)
                    if all(o.type != p for o in found)
                ]
        return found

    def _suspended(self, t: CardType, f: Facts) -> tuple[Reason, ...]:
        """What suspends every verdict of the card, whatever its pieces: an interactive deposit still waits for its answers, or a line of
        its journal waits for its answer (`waiting`: the session's when only a session may give it, else the Director's)."""
        return (
            *((Reason("talk", "handler", "discussion en cours"),) if f.talking else ()),
            *(
                Reason(
                    "question",
                    "director",
                    f"réponses à « {a.label} »" if (a := t.artifact(u)) is not None else f"réponses à {u}",
                    type=u,
                    label=a.label if a is not None else u,
                )
                for u in f.unresolved
            ),
            *(
                Reason(
                    "question",
                    "handler" if w.by == SESSION_ONLY else "director",
                    "question en attente",
                    label=w.kind.label,
                    line=w.line.id,
                )
                for w in self.waiting(f)
            ),
        )

    def _reasons(self, t: CardType, x: Decision, f: Facts) -> tuple[Reason, ...]:
        """Why the decision `x`, asked, is not receivable: its pieces, then what suspends it. Empty: it is."""
        pieces_ = tuple(
            Reason("stale" if o.stale else "missing", "handler", o.words, o.type, o.label, o.feedback) for o in self._due(t, x, f)
        )
        return (*pieces_, *self._suspended(t, f))

    def held(self, f: Facts) -> tuple[tuple[Decision, tuple[Reason, ...]], ...]:
        """The decisions asked and not receivable, each with its reasons (`_reasons`), in the order its type declares them."""
        t = self.type_of(f)
        found = [(x, self._reasons(t, x, f)) for x in self._asked(t, f)]
        return tuple((x, r) for x, r in found if r)

    def _whence(self, t: CardType, state: str, s: State) -> str:
        """Why a card of type `t` at `state` may not come to `s` by its `from` (empty: it may). A stray (at a state off its type's path,
        or that the board does not declare, or none) may enter any state of its path: `from` holds only for a card on its path."""
        sources = self.sources(t, s)
        if sources is None or state in sources or not self.on_path(t, state):
            return ""
        return f"on n'entre dans {s.id} que depuis {', '.join(sources) or 'aucun état'}, pas depuis {state}"

    def retype(self, f: Facts, to: str) -> CardType:
        """The type a card with these facts may take, or the refusal says why: the board declares `to`, and its path holds the card's
        state. A card off its type (its own no longer declared) may take any."""
        t = self.type(to) if to else None
        if t is None:
            raise invalid(
                "TYPE", f"le board « {self.name} » n'a pas de type de carte {to!r} : {', '.join(x.id for x in self.types) or 'aucun'}"
            )
        if self.type_of(f) is not OFF and not (t.states == () or f.state in t.states):
            able = [x.id for x in self.types if (not x.states or f.state in x.states) and x.id != f.type]
            raise refused(
                "PATH",
                f"une carte « {t.label} » ne passe pas par {f.state} : depuis {f.state}, une carte peut devenir {', '.join(able) or 'aucun autre type'}",
            )
        return t

    def parent_type(self, f: Facts) -> CardType | None:
        """The type a split gives the card with these facts: None without `[split] parent` or when the card is already of it; else that
        type if its path holds the card's state. Or the refusal says why the card cannot be split here: `PATH` (the mother's path misses
        the state), `NO_REUNION` (no gate that reads her sub-cards is ahead of her there, so she would never be woken)."""
        own = self.type_of(f)
        t = self.type(self.parent) if self.parent else None  # type("") is the board's first type, not none
        mother = t or own
        if t is not None and own is not t and t.states and f.state not in t.states:
            raise refused(
                "PATH",
                f"le board « {self.name} » fait de ses cartes mères des cartes « {t.label} », qui ne passent pas par {f.state} : la carte ne se découpe pas à cet état",
            )
        if not self.reunites(mother, f.state):
            raise refused(
                "NO_REUNION",
                f"le board « {self.name} » : une carte mère « {mother.id} » à {f.state} n'a devant elle aucun état qui attende ses sous-cartes "
                f'(`when = {{ children = "ended" }}`) : elle ne serait jamais réveillée ; la carte ne se découpe pas',
            )
        return None if t is None or own is t else t

    def retypes(self, f: Facts) -> tuple[tuple[CardType, str], ...]:
        """Each type of the board but the card's, with why the card may not take it now (empty: it may): `retype`, asked of each."""
        found: list[tuple[CardType, str]] = []
        for t in self.types:
            if t.id == self.type_of(f).id:
                continue
            try:
                self.retype(f, t.id)
            except DomainError as e:
                found.append((t, e.why))
            else:
                found.append((t, ""))
        return tuple(found)

    def _closing(self, t: CardType) -> frozenset[str]:
        """The decisions the board takes last before an end `success`, as the gates say it: walking back from each success state of `t`'s
        path along `sources`, the decisions asked by the first state that asks any (the success state itself, else what leads to it). A
        board that declares no such gate has none. Read on the graph, never on a name."""
        path = [s for s in self.states if self.on_path(t, s.id)]
        found: set[str] = set()
        seen: set[str] = set()
        queue = [s for s in path if s.end == "success"]
        while queue:
            s = queue.pop()
            if s.id in seen:
                continue
            seen.add(s.id)
            if asked := {c.decision for c in s.when if isinstance(c, Decided)}:
                found |= asked
            elif (src := self.sources(t, s)) is not None:
                queue.extend(p for p in path if p.id in src)
        return frozenset(found)

    def _validating(self, f: Facts) -> bool:
        """Whether the card is at its validation: a closing decision (`closing`) is awaited or was taken since the last deposit of its pieces
        (so it stays true once the Go is given, at the state that follows), or the card ended in success."""
        t = self.type_of(f)
        closing = self._closing(t)
        return (
            self.outcome(f.state) == "success"
            or any(x.id in closing for x in self.awaited(f))
            or any(self._taken(t, x, f) for x in closing)
        )

    def outcome(self, state: str) -> str:
        """How a card at `state` has finished, as its board says: "success", "failure", or "" (in progress)."""
        s = self.state(state)
        return s.end if s is not None else ""

    def moves(self, f: Facts) -> tuple[tuple[State, str], ...]:
        """Each state of the board but the card's, with why the card may not enter it now (empty: it may): `admit`, asked of each."""
        found: list[tuple[State, str]] = []
        for s in self.states:
            if s.id == f.state:
                continue
            try:
                self.admit(f, s.id)
            except DomainError as e:
                found.append((s, e.why))
            else:
                found.append((s, ""))
        return tuple(found)

    def _owed(self, f: Facts) -> tuple[Owed, ...]:
        """What the card's handler must deposit, when that is all that holds the card (the Director owes nothing): the artifacts the
        card still lacks to enter the next state of its path (a deposit, what was demanded), and the pieces of the decisions that are due
        (`due`), each with why: absent, or deposited before the last answer (`Owed.stale`). Empty: nothing is owed, or the Director holds
        the card: a decision of the next state awaits him (`awaited`). A verdict taken not green is the handler's (`_sent_back`)."""
        t = self.type_of(f)
        path = [s.id for s in self.states if self.on_path(t, s.id)]
        if f.state not in path or f.state == path[-1]:
            return ()
        s = self.state(path[path.index(f.state) + 1])
        if s is None or self._whence(t, f.state, s):
            return ()
        failed = [c for c in s.when if not holds(t, c, f, s.id)]
        if any(isinstance(c, Decided) and self._hold(t, c, f, s.id).who == DIRECTOR_ONLY for c in failed):
            return ()
        types = [c.type for c in failed if isinstance(c, Deposited)] + [
            a for c in failed if isinstance(c, Demanded) for a in lacking(t, f, s.id)
        ]
        found = [Owed(a.label if (a := t.artifact(x)) is not None else x, False, "", s.label) for x in types]
        for x in self.due(f):
            found += self._due(t, x, f)
        found += self._sent_back(t, f)
        first: dict[str, Owed] = {}
        for o in found:
            first.setdefault(o.label, o)
        return tuple(first.values())

    def _returned(self, f: Facts) -> str:
        """The verdicts the card may be asked and that were taken not green, in words (`verdict « X » : option`), pieces or none: the
        handler's turn until the card comes back to its gate. Empty: none."""
        t = self.type_of(f)
        found = []
        for x in self._candidates(t, f.state):
            last = f.decisions.get(x.id)
            if last is not None and self._taken(t, x.id, f) and not ((o := x.option(last[0])) is not None and o.green):
                found.append(f"verdict « {x.label} » : {o.label if o else last[0]}")
        return ", ".join(found)

    def _sent_back(self, t: CardType, f: Facts) -> list[Owed]:
        """The pieces, deposited, of the verdicts the card may be asked and that were taken not green (`_taken`: since the last deposit,
        before the card's last move is not yet over): the handler deposits them again, or the card comes back to its gate and they are asked
        on the same pieces."""
        found: list[Owed] = []
        for x in self._candidates(t, f.state):
            last = f.decisions.get(x.id)
            if last is None or not self._taken(t, x.id, f) or ((o := x.option(last[0])) is not None and o.green):
                continue
            found += [
                Owed(a.label if (a := t.artifact(p)) is not None else p, False, o.label if o else last[0], x.label, last[1])
                for p in pieces(t, x, f)
                if p in f.deposits
            ]
        return found

    def _taken(self, t: CardType, decision: str, f: Facts) -> bool:
        """Whether a decision was taken since the last deposit of its pieces, and, when its option is not green, since the card last moved:
        a verdict sent back is asked again when the card comes back to its gate (a `state` line) or its pieces are deposited again."""
        x = t.decision(decision)
        last = f.decisions.get(decision)
        if x is None or last is None or last[1] < max((f.deposits.get(a, 0) for a in pieces(t, x, f)), default=0):
            return False
        o = x.option(last[0])
        return bool(o and o.green) or last[1] > f.moved

    def _verdicts(self, f: Facts) -> list[tuple[Decision, bool]]:
        """The decisions asked and not taken: of its type, asked by a condition of a state the card may come to (by `from`), and none
        taken since the last deposit of their pieces, in the order its type declares them; each with whether the Director holds it
        (awaited: its pieces are all deposited, after the last interactive deposit or answer, `Facts.interactive_at`) or the
        handler (due: a piece is absent or older than the answers: the answer opens nothing, the pieces are deposited again).
        None while an interactive deposit waits for its answer (`Facts.unresolved`)."""
        t = self.type_of(f)
        if self._suspended(t, f):
            return []
        return [(x, not self._due(t, x, f)) for x in self._asked(t, f)]

    def _asked(self, t: CardType, f: Facts) -> list[Decision]:
        """The decisions of its type asked by a condition of a state the card may come to (by `from`) and none taken since the last
        deposit of their pieces, in the order its type declares them."""
        return [x for x in self._candidates(t, f.state) if not self._taken(t, x.id, f)]

    def _candidates(self, t: CardType, state: str) -> tuple[Decision, ...]:
        """The decisions of `t` asked by a condition of a state a card at `state` may come to, in its type's order: a function of
        (type, state) alone, kept."""
        key = (t.id, state)
        if (kept := self._candidate_cache.get(key)) is None:
            asked = {
                c.decision
                for s in self.states
                if s.id != state and self.on_path(t, s.id) and not self._whence(t, state, s)
                for c in s.when
                if isinstance(c, Decided)
            }
            kept = self._candidate_cache[key] = tuple(x for x in t.decisions if x.id in asked)
        return kept

    def awaited(self, f: Facts) -> tuple[Decision, ...]:
        """The decisions a card awaits: those of `_verdicts` that are the Director's, in the order its type declares them."""
        return tuple(x for x, mine in self._verdicts(f) if mine)

    def due(self, f: Facts) -> tuple[Decision, ...]:
        """The decisions a card is due: asked, not taken, and whose pieces are absent or deposited before the last answer, so
        the handler must deposit them (again) before the Director is asked. None while an interactive deposit waits for its answer."""
        return tuple(x for x, mine in self._verdicts(f) if not mine)

    def allow(self, f: Facts, decision: str, option: str, note: str) -> tuple[Decision, Option]:
        """A decision the card may be given, or the refusal says why: its type declares it and the option, the note it asks for is
        there, and it is awaited (`awaited`: receivable), else `NOT_RECEIVABLE` with its reasons. Who takes it is not the board's question: always the Director (ADR 0065)."""
        t = self.type_of(f)
        x = t.decision(decision)
        if x is None:
            known = ", ".join(y.id for y in t.decisions) or "aucune"
            raise invalid("DECISION", f"le type « {t.label} » n'a pas de décision {decision!r} : {known}")
        o = x.option(option)
        if o is None:
            raise invalid("OPTION", f"la décision « {x.label} » n'a pas d'option {option!r} : {', '.join(y.id for y in x.options)}")
        if o.note and not note.strip():
            raise invalid("NOTE", f"« {o.label} » se prend avec une note : ce qui ne va pas, pour le handler")
        if x not in self.awaited(f):
            why = next((r for y, r in self.held(f) if y.id == x.id), ())
            raise refused(
                "NOT_RECEIVABLE",
                f"la décision « {x.label} » n'est pas recevable : {', '.join(f'{r.what} (main : {HANDS[r.who]})' for r in why)}"
                if why
                else f"la décision « {x.label} » n'est pas demandée maintenant",
            )
        return x, o

    def demand(
        self, f: Facts, to: str, required: Sequence[str], optional: Sequence[str], anytime: bool = False
    ) -> tuple[str, tuple[str, ...], tuple[str, ...]]:
        """What a demand for the card's next step may be, or the refusal says why: the state it aims at (`to`; "" the next state of the
        card type's path), which lies ahead of the card on that path, and the types of artifact it asks (each once), at least one, each
        declared by the card's type and asked required or optional, not both; each one of the state's `demandable` (ADR 0044, D4: a state with
        none is asked nothing, and declaring some makes it apply demands). Returns the state and the required and optional types.
        `anytime` is a wish (ADR 0044, D1 bis): no step and never required, so it takes any type the card's type declares, wherever the
        card is, and returns no step; it holds no gate."""
        t = self.type_of(f)
        if anytime and (to or required):
            raise invalid("DEMAND", "un souhait est sans étape et facultatif")
        asked = (*dict.fromkeys(required), *dict.fromkeys(optional))
        if not asked:
            raise invalid("DEMAND", "une demande nomme au moins un type d'artefact")
        for a in asked:
            if a in required and a in optional:
                raise invalid("DEMAND", f"« {a} » est demandé obligatoire et facultatif : l'un ou l'autre")
            if t.artifact(a) is None:
                known = ", ".join(y.id for y in t.artifacts) or "aucun"
                raise invalid("ARTIFACT", f"le type « {t.label} » n'a pas de type d'artefact {a!r} : {known}")
        if anytime:
            return "", (), tuple(dict.fromkeys(optional))
        if to and self.state(to) is None:
            raise invalid("STATE", f"le board « {self.name} » n'a pas d'état {to!r} : {', '.join(x.id for x in self.states)}")
        path = [s.id for s in self.states if self.on_path(t, s.id)]
        if f.state not in path:
            raise invalid("PATH", f"la carte est à {f.state or 'aucun état'}, hors du chemin de son type : pas d'étape à venir")
        ahead = path[path.index(f.state) + 1 :]
        if (to or (ahead[0] if ahead else "")) not in ahead:
            raise invalid("STEP", f"une demande vise une étape à venir : {', '.join(ahead) or 'aucune'}")
        step = self.state(to or ahead[0])
        if step is None or not step.demandable:
            raise invalid("DEMAND", f"l'état « {to or ahead[0]} » ne se laisse rien demander : le board n'y déclare pas de demandable")
        if out := [a for a in asked if a not in step.demandable]:
            raise invalid("DEMAND", f"« {out[0]} » ne se demande pas pour l'état « {step.id} » : {', '.join(step.demandable)}")
        return step.id, tuple(dict.fromkeys(required)), tuple(dict.fromkeys(optional))

    def ask_steps(self, f: Facts) -> tuple[State, ...]:
        """The states a demand may aim at for this card: those ahead of it on its type's path that declare `demandable` types,
        in the path's order; none for a card off its path."""
        t = self.type_of(f)
        path = [s for s in self.states if self.on_path(t, s.id)]
        here = next((i for i, s in enumerate(path) if s.id == f.state), None)
        return () if here is None else tuple(s for s in path[here + 1 :] if s.demandable)

    def demands(self, f: Facts) -> list[Wanted]:
        """The artifact types demanded for the card, state by state in the board's order, then its wishes (no state), each required or not, deposited after the
        demand or not, and whether the board asks for it anyway (a condition of the state names it)."""
        t = self.type_of(f)
        found: list[Wanted] = []
        for s in self.states:
            if (ask := f.demands.get(s.id)) is None:
                continue
            always = {c.type for c in s.when if isinstance(c, Deposited)}
            for required, types in ((True, ask.required), (False, ask.optional)):
                found += [Wanted(s.id, a, required, f.deposits.get(a, 0) > ask.place, a in always) for a in types if t.artifact(a)]
        found += [Wanted("", a, False, f.deposits.get(a, 0) > place, False) for a, place in f.wishes.items() if t.artifact(a)]
        return found

    def writable(self, f: Facts, author: str) -> tuple[JournalKind, ...]:
        """The kinds of line a caller of this kind may write to the card's journal on its own, in the order its type declares them: a
        kind that answers another names the line it answers (`waiting` says which, and with what the Director may answer it)."""
        return tuple(k for k in self.type_of(f).journal if may_write(k, author) and not k.answers)

    def allow_write(self, f: Facts, kind: str, author: str, to: int = 0) -> JournalKind:
        """A kind of line the card's journal takes from this author, or the refusal says why: its type declares it (the core's own
        kinds are its verbs'), its `by` lets this author write it, and `to` (the place of a line) is given when the kind answers one,
        names a line of the journal (else not found) of the kind it answers (else invalid) that is not yet answered (else refused), and
        is given for no other kind."""
        t = self.type_of(f)
        k = t.kind(kind)
        if k is None:
            known = ", ".join(x.id for x in t.journal) or "aucun"
            raise invalid("KIND", f"le journal d'une carte « {t.label} » ne prend pas de ligne {kind!r} : {known}")
        if not may_write(k, author):
            who = "le Directeur" if k.by == DIRECTOR_ONLY else "une session"
            raise refused("NOT_YOURS", f"une ligne « {k.label} » s'écrit par {who} seulement")
        asked = t.kind(k.answers)
        if asked is None:
            if to:
                raise invalid("TO", f"une ligne « {k.label} » ne répond à rien : pas de --to")
            return k
        places = ", ".join(str(w.line.id) for w in self.waiting(f) if w.kind.id == asked.id)
        waits = f" (celles qui attendent : {places})" if places else " (aucune n'attend)"
        if not to:
            raise invalid("TO", f"une ligne « {k.label} » répond à une ligne « {asked.label} » du journal : --to en donne la place{waits}")
        line = next((x for x in f.lines if x.id == to), None)
        if line is None:
            raise not_found("TO", f"le journal n'a pas de ligne {to}{waits}")
        if line.kind != asked.id:
            raise invalid("TO", f"la ligne {to} n'est pas une ligne « {asked.label} »{waits}")
        if (to, asked.id) in t.answered(f):
            raise refused("ANSWERED", f"la ligne {to} « {asked.label} » a déjà sa réponse{waits}")
        return k

    def waiting(self, f: Facts) -> tuple[Waiting, ...]:
        """The lines of the card's journal that wait for an answer: those of a kind that another kind of its type answers,
        until a line of such a kind names them. In the journal's order. The core knows only this form, never what a line asks."""
        t = self.type_of(f)
        done = t.answered(f)
        found: list[Waiting] = []
        for x in f.lines:
            k = t.kind(x.kind)
            if k is not None and (x.id, k.id) not in done and (answering := t.answering(k.id)):
                found.append(Waiting(x, k, answering))
        return tuple(found)

    @property
    def weighed(self) -> tuple[str, ...]:
        """The kinds of line of its types that take part in an answer, whether they answer or are answered, sorted: what a card's
        journal is read for, besides the core's own kinds, to know what waits."""
        kinds = {x for t in self.types for k in t.journal if k.answers for x in (k.id, k.answers)}
        if any(isinstance(c, Tested) for s in self.states for c in s.when):  # `Tested` compares a core kind a page would not read
            kinds.add("measured")
        return tuple(sorted(kinds))
