"""definition: what a board's file declares, read whole (`Definition`), pure: the cycle of its cards and the cycle of its lanes
(`Cycle`: their states in order, the one a card is born in, its end states, its types and their paths, its graph), its columns, how it
weighs its cards' activity, the agents it declares and its routines (`Routine`, ADR 0041). A cycle judges a card or a lane on its facts
(`model.Facts`): which state it may enter and why not, which decisions it awaits, which line its journal takes, which type it may take.
`changed` says what a new definition did to a board's states. The file is read into it by `grammar.parse`."""

from __future__ import annotations

import re
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import Any

from debussy.artifact import ArtifactType
from debussy.board.model import (
    DEFAULT_ICON,
    DIRECTOR_ONLY,
    MASTER_POST,
    OFF,
    OTHERS,
    Activity,
    AllCards,
    AllLanes,
    CardType,
    Column,
    Condition,
    Decided,
    Decision,
    Demanded,
    Deposited,
    Facts,
    JournalKind,
    Option,
    Post,
    State,
    Waiting,
    Wanted,
    Watch,
    brief,
    holds,
    lacking,
    may_write,
)
from debussy.kernel.errors import DomainError, invalid, not_found, refused


@dataclass(frozen=True)
class Edge:
    """A `from` of the board's graph (`Cycle.workflow`): a card may go `source` → `target`; `types`: the card types that may; `back`:
    it goes back in the declaration order."""

    source: str
    target: str
    types: tuple[str, ...]
    back: bool


def state_lines(text: str) -> list[int]:
    """The line (from 1) of each `[[states]]` header of a definition's text, in order: where an editor puts its cursor for a state."""
    return [text.count("\n", 0, m.start()) + 1 for m in re.finditer(r"^[ \t]*\[\[states\]\]", text, re.M)]


@dataclass(frozen=True)
class Cycle:
    """The life cycle of a board's cards (`Definition.cards`), or of its lanes (`Definition.lanes`, one step higher: the same rules,
    `noun` saying which): its states, in order, the one a card is born in, those where it is done
    (its end states, `State.end`), and its card types (what a card of each carries, and its path; none: the board takes no card). Its
    rules judge a card on its facts: where a new card of a type is born (`birth`), which state it may enter (`admit`, `moves`; a stray,
    off its type's path, may enter any of it), which type it may take (`retype`, `retypes`), the decisions it awaits and may be given
    (`awaited`, `allow`), the kinds of line its journal takes (`writable`, `allow_write`) and the lines of it that wait for an answer
    (`waiting`)."""

    name: str  # the board's name, which its refusals name
    states: tuple[State, ...]
    start: str
    types: tuple[CardType, ...] = ()
    noun: str = "carte"  # what it is the cycle of, which its refusals say: "carte" or "lane"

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
        """What a person reads of the post of a type's orchestrator (ADR 0042, D3): a card type's Orchestrator, a lane type's Lane Master."""
        return f"Orchestrateur des cartes « {t.label} »" if self.noun == "carte" else f"Lane Master des lanes « {t.label} »"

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

        def asked(c: Condition, a: ArtifactType) -> bool:
            if isinstance(c, Deposited):
                return c.type == a.id
            x = t.decision(c.decision) if isinstance(c, Decided) else None
            return x is not None and a.id in x.on

        def stage(a: ArtifactType) -> int | None:
            i = next((i for i, s in enumerate(path) if any(asked(c, a) for c in s.when)), None)
            return None if i is None else max(i - 1, 0)

        at = {a.id: stage(a) for a in t.artifacts if not a.group}
        if all(i is None for i in at.values()):
            return t.artifacts
        filed = [a if a.group else replace(a, group=OTHERS if at[a.id] is None else path[at[a.id] or 0].label) for a in t.artifacts]
        rank = {a.id: (0, at[a.id] or 0) if at.get(a.id) is not None else (2 if a.id in at else 1, 0) for a in t.artifacts}
        return tuple(sorted(filed, key=lambda a: rank[a.id]))

    def describe(self, c: Condition) -> str:
        """A condition in words, for a person (and for the orchestrator): `un artefact « Le cadrage »`."""
        match c:
            case Deposited(type=a):
                found = next((x for t in self.types if (x := t.artifact(a))), None)
                return f"un artefact « {found.label if found else a} »"
            case Decided(decision=x):
                dx = next((y for t in self.types if (y := t.decision(x))), None)
                return f"une décision verte « {dx.label if dx else x} »"
            case AllCards(states=ss):
                return f"toutes ses cartes à l'un de ces états : {', '.join(ss)}"
            case AllLanes(states=ss):
                return f"toutes les lanes qui y atterrissent à l'un de ces états : {', '.join(ss)}"
            case Demanded():
                return "les artefacts que le Directeur en a demandés"

    def _lack(self, t: CardType, c: Condition, f: Facts, to: str) -> str:
        """What a condition that does not hold asks, in words: `describe`, and for what was demanded, the artifacts still missing."""
        if isinstance(c, Demanded):
            labels = ", ".join(f"« {a.label} »" for x in lacking(t, f, to) if (a := t.artifact(x)) is not None)
            return f"les artefacts demandés : {labels}"
        return self.describe(c)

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
            raise refused("PATH", f"une {self.noun} « {t.label} » ne passe pas par {to} : son chemin est {' → '.join(t.states)}")
        if why := self._whence(t, f.state, s):
            raise refused("FROM", why)
        if failed := [c for c in s.when if not holds(t, c, f, to)]:
            why = f"pour entrer dans {to}, il faut {' et '.join(self._lack(t, c, f, to) for c in failed)}"
            briefs = [b for c in failed for b in self._briefs(t, c, f, to)]
            raise refused("CONDITION", "\n".join([why, *briefs]))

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
                "TYPE", f"le board « {self.name} » n'a pas de type de {self.noun} {to!r} : {', '.join(x.id for x in self.types) or 'aucun'}"
            )
        if self.type_of(f) is not OFF and not (t.states == () or f.state in t.states):
            able = [x.id for x in self.types if (not x.states or f.state in x.states) and x.id != f.type]
            raise refused(
                "PATH",
                f"une {self.noun} « {t.label} » ne passe pas par {f.state} : depuis {f.state}, une {self.noun} peut devenir {', '.join(able) or 'aucun autre type'}",
            )
        return t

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

    def awaited(self, f: Facts) -> tuple[Decision, ...]:
        """The decisions a card awaits: of its type, asked by a condition of a state it may come to (by `from`), the artifacts they are
        on deposited, and none taken since their last deposit. In the order its type declares them. None while an interactive deposit
        waits for its answer (`Facts.unresolved`), and a decision is awaited only on artifacts deposited after the last interactive
        deposit (`Facts.interactive_at`): the answer opens nothing, the orchestrator deposits the pieces again."""
        t = self.type_of(f)
        if f.unresolved:
            return ()
        asked = {
            c.decision
            for s in self.states
            if s.id != f.state and self.on_path(t, s.id) and not self._whence(t, f.state, s)
            for c in s.when
            if isinstance(c, Decided)
        }
        found: list[Decision] = []
        for x in t.decisions:
            if x.id not in asked or any(f.deposits.get(a, 0) < f.interactive_at or a not in f.deposits for a in x.on):
                continue
            last = f.decisions.get(x.id)
            if last is None or last[1] < max((f.deposits[a] for a in x.on), default=0):
                found.append(x)
        return tuple(found)

    def allow(self, f: Facts, decision: str, option: str, note: str, director: bool) -> tuple[Decision, Option]:
        """A decision the card may be given, or the refusal says why: its type declares it and the option, the note it asks for is
        there, the artifacts it is on were deposited, and `by = "director"` is taken by the Director (`director`: the caller is)."""
        t = self.type_of(f)
        x = t.decision(decision)
        if x is None:
            known = ", ".join(y.id for y in t.decisions) or "aucune"
            raise invalid("DECISION", f"le type « {t.label} » n'a pas de décision {decision!r} : {known}")
        o = x.option(option)
        if o is None:
            raise invalid("OPTION", f"la décision « {x.label} » n'a pas d'option {option!r} : {', '.join(y.id for y in x.options)}")
        if o.note and not note.strip():
            raise invalid("NOTE", f"« {o.label} » se prend avec une note : ce qui ne va pas, pour l'orchestrateur")
        if x.by == DIRECTOR_ONLY and not director:
            raise refused("DIRECTOR_ONLY", f"la décision « {x.label} » est prise par le Directeur seul")
        if missing := [a for a in x.on if a not in f.deposits]:
            labels = ", ".join(f"« {a.label} »" for a in t.artifacts if a.id in missing)
            raise refused("NO_ARTIFACT", f"la décision « {x.label} » se prend sur {labels} : pas encore déposé")
        return x, o

    def demand(self, f: Facts, to: str, required: Sequence[str], optional: Sequence[str]) -> tuple[str, tuple[str, ...], tuple[str, ...]]:
        """What a demand for the card's next step may be, or the refusal says why: the state it aims at (`to`; "" the next state of the
        card type's path), which lies ahead of the card on that path, and the types of artifact it asks (each once), at least one, each
        declared by the card's type and asked required or optional, not both; each one of the state's `demandable` (ADR 0044, D4: a state with
        none is asked nothing, and declaring some makes it apply demands). Returns the state and the required and optional types."""
        t = self.type_of(f)
        asked = (*dict.fromkeys(required), *dict.fromkeys(optional))
        if not asked:
            raise invalid("DEMAND", "une demande nomme au moins un type d'artefact")
        for a in asked:
            if a in required and a in optional:
                raise invalid("DEMAND", f"« {a} » est demandé obligatoire et facultatif : l'un ou l'autre")
            if t.artifact(a) is None:
                known = ", ".join(y.id for y in t.artifacts) or "aucun"
                raise invalid("ARTIFACT", f"le type « {t.label} » n'a pas de type d'artefact {a!r} : {known}")
        if to and self.state(to) is None:
            raise invalid("STATE", f"le board « {self.name} » n'a pas d'état {to!r} : {', '.join(x.id for x in self.states)}")
        path = [s.id for s in self.states if self.on_path(t, s.id)]
        if f.state not in path:
            raise invalid("PATH", f"la {self.noun} est à {f.state or 'aucun état'}, hors du chemin de son type : pas d'étape à venir")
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
        """The artifact types demanded for the card, state by state in the board's order, each required or not, deposited after the
        demand or not, and whether the board asks for it anyway (a condition of the state names it)."""
        t = self.type_of(f)
        found: list[Wanted] = []
        for s in self.states:
            if (ask := f.demands.get(s.id)) is None:
                continue
            always = {c.type for c in s.when if isinstance(c, Deposited)}
            for required, types in ((True, ask.required), (False, ask.optional)):
                found += [Wanted(s.id, a, required, f.deposits.get(a, 0) > ask.place, a in always) for a in types if t.artifact(a)]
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
            raise invalid("KIND", f"le journal d'une {self.noun} « {t.label} » ne prend pas de ligne {kind!r} : {known}")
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
        """The lines of the card's journal that wait for an answer (ADR 0024, D13): those of a kind that another kind of its type answers,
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
        return tuple(sorted({x for t in self.types for k in t.journal if k.answers for x in (k.id, k.answers)}))


@dataclass(frozen=True)
class Routine:
    """A card the board opens by itself (ADR 0041): `every` minutes apart, of `type` (empty: the board's first), with this `title` and
    `brief`, when the conditions hold: the account's `quota` at worst this level, at least `places` places left (empty, 0: no condition)."""

    id: str
    label: str
    every: int
    title: str
    type: str = ""
    brief: str = ""
    quota: str = ""
    places: int = 0


@dataclass(frozen=True)
class Preset:
    """A named set of settings of a board's pace (ADR 0054), applied at once: the board's `capacity` (None: not named, 0: no limit),
    the capacity of the states it names (`states`; 0 lifts it) and, when `paused` is not None, the states paused: the others resumed."""

    id: str
    label: str
    capacity: int | None = None
    states: tuple[tuple[str, int], ...] = ()
    paused: tuple[str, ...] | None = None

    def holds(self, capacity: int, by_state: Mapping[str, int], paused: Collection[str]) -> bool:
        """Whether the settings read (`capacity`, `by_state`, the `paused` states) are still what this preset says on what it names."""
        return (
            (self.capacity is None or self.capacity == capacity)
            and all(by_state.get(s, 0) == n for s, n in self.states)
            and (self.paused is None or set(self.paused) == set(paused))
        )


@dataclass(frozen=True)
class TestStep:
    """One step of the suite `debussy test` runs for the board's cards (ADR 0052, D7): `argv`, its command split like a shell would and run
    without one, in `cwd` (relative to the repository's root, empty: the root); `heavy`: it goes through the queue."""

    __test__ = False  # not a test of pytest's

    id: str
    argv: tuple[str, ...]
    cwd: str = ""
    heavy: bool = False


@dataclass(frozen=True)
class Repository:
    """A repository a board's cards move forward (ADR 0056): its `id` (a word, which names it in the board), `repository` (owner/name), its `role`
    (what is found in it, one line, for the agents), and whether it is the board's `default` one."""

    id: str
    repository: str
    role: str = ""
    default: bool = False


@dataclass(frozen=True)
class Definition:
    """A board as its file declares it, checked whole: the cycle of its cards (`cards`: its states, the one a card is born in, its end
    states, its card types, the implicit one when the file gives none), its `columns`, always filled (a column per state when the file
    gives none), how it weighs its cards' `activity` (the board's, not a cycle's: ADR 0024, D14) and the cycle of its `lanes` (empty when
    the file has no `lanes`: the board opens none)."""

    name: str
    cards: Cycle
    columns: tuple[Column, ...]
    description: str = ""
    master: Post | None = MASTER_POST  # its Board Master's post (ADR 0042); None: `master = false`, it has none
    repositories: tuple[Repository, ...] = ()  # none: the default one is the instance's Product, which the file does not name
    icon: str = DEFAULT_ICON
    color: str = ""  # empty: none
    is_self: bool = False  # the board of the instance itself (`self = true`): one at most in an instance, which the Board service holds
    activity: Activity = field(default_factory=Activity)
    agents: tuple[tuple[str, dict[str, Any]], ...] = ()  # the agents it declares for its assignments, as their tables say them: read as
    # agents by the Agent brick's grammar (`rules.declared`), each completing the instance's and the core's of its id
    lanes: Cycle = field(default_factory=lambda: Cycle("", (), "", noun="lane"))
    routines: tuple[Routine, ...] = ()
    presets: tuple[Preset, ...] = ()  # the named sets of settings of its pace the Director applies (ADR 0054)
    watch: Watch | None = None  # its task masters' post, its pool and its threshold (ADR 0046); None: no task master
    model: str = ""  # the core's model its file takes (`model = "poste"`, ADR 0051); empty: it declares its own definition
    tests: tuple[TestStep, ...] = ()  # the steps `debussy test` runs for its cards, in order (`[[test]]`, ADR 0052); none: the default's
    legacy_repository: bool = False  # the file says `[board] repository`, the former form, read as one default repository: to migrate

    @property
    def default_repository(self) -> str:
        """The default repository's owner/name; empty when the file names none (the instance's Product is it)."""
        return next((r.repository for r in self.repositories if r.default), "")

    @property
    def migration(self) -> str:
        """What a file that says `[board] repository` is to say instead: its `[[repositories]]`; empty when it says it the new way."""
        if not self.legacy_repository:
            return ""
        r = self.repositories[0]
        return f'[[repositories]]\nid = "{r.id}"\nrepository = "{r.repository}"\ndefault = true\n'

    def agent(self, id: str) -> dict[str, Any] | None:
        """The table in which the board declares the agent `id`, None when it declares nothing of it."""
        return next((r for i, r in self.agents if i == id), None)

    def posts(self) -> list[tuple[str, Post]]:
        """Every post the board gives, in its file's order, each with what a person reads of it (ADR 0042, D3)."""
        found = [("Board Master", self.master)] if self.master else []
        found += [(stage_post(s.label), s.master) for s in self.cards.states if s.master]
        found += [(self.cards.post(t), t.orchestrator) for t in self.cards.types if t.orchestrator]
        found += [(self.lanes.post(t), t.orchestrator) for t in self.lanes.types if t.orchestrator]
        found += [("Task Master", self.watch.master)] if self.watch else []
        return found


def repositories_of(x: Definition, product: str) -> tuple[Repository, ...]:
    """The repositories of a board: its file's, or the instance's Product alone when its file names none (none without a Product)."""
    return x.repositories or ((Repository("product", product, "", True),) if product else ())


def stage_post(label: str) -> str:
    """What a person reads of the Stage Master's post of a state, by its label (`Definition.posts`)."""
    return f"Stage Master de l'état « {label} »"


def changed(before: Definition | None, after: Definition) -> str:
    """What a new definition did to a board's states, a word each: the states it gained (`+review`), then those it lost (`-qa`); empty
    when it kept them all (it changed a label, a rule, a role…). What the journal's `defined` line says. `before`
    None: the definition it replaces no longer reads, so nothing is compared."""
    if before is None:
        return ""
    old, new = [s.id for s in before.cards.states], [s.id for s in after.cards.states]
    return " ".join([*(f"+{s}" for s in new if s not in old), *(f"-{s}" for s in old if s not in new)])
