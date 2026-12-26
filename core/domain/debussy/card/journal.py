"""journal: a card's journal, read in one place (the module Journal, `debussy.journal`, keeps its lines; this file is Card's: what
they say). It touches no file, no process, no ledger: it is handed the lines the module Journal holds for the card (`card:<n>`),
what its deposits hold (`held`: their rows in the module Artefact's table, by place; ADR 0060), what their boards call their words, and
the parties' names, and returns what the card shows of them, the brick's views. A line's data is written and read here, and nowhere
else, but for the keys the board folds (`board.fold`: an artifact's `type`, a decision's `decision` and `option`, a demand's `for`,
`required` and `optional`): they are written here and read there. A deposit's line keeps its type alone (the event); what it holds is
read from its row (the thing), never from the line.

The **journal** is the ordered, append-only list of what happened to a card, each line typed and signed by who declared it: the only
truth about the card. Each line keeps the state the card was at once it was written (the one a `state` line enters), so a journal is
read at any scope: a card's, a board's (the lines of its cards), a state's (the lines written while a card was at one state of a board),
the instance's (every card's line). Lines always come in the journal's order.

    deposit(…) / decision(…) / demand(…) / answer(…) / written(…)   the line of an artifact deposited, of a decision taken, of a demand
                                                   for a step, of a question answered, of a kind its type declares (naming the line
                                                   it answers: `to`)
    measured(card, at, actor, m, state) / measurement(line)   the line of a card's measure (ADR 0072) and the measure it holds, read back
    commented(…) / reviews(lines, files, names) / review_message(…)   the line of a comment (on a capture, or on a line of the diff),
                                                   the comments made on the lines of each file of the diff, what a review tells
    chosen(line) / replied(line) / answered(line)  what such a line holds, typed
    facts(state, lines, held)                      what a board reads of a card: its last deposit of each type, its last decision of each,
                                                   and its lines, each with its kind and the place of the line it answers
    artifacts(lines, held, words, names) / decisions(lines, names)   the deposits and the decisions, as the card shows them; taken(line, names)
    groups(lines, held, words, names, awaited)     its artifacts by category and type, each type with its versions; seals(lines, words),
                                                   the places that close a version
    course(lines, words, shape, state, now, awaited) / since(lines)    its course (its type's shape, filled), and when it entered the state it is at
    awaiting(found, lines, held, words, names, now) / waited(lines, words)   what it awaits since when; how long the Director took
    waiting(found, lines, names)                   the lines that wait for an answer, each with what it says
    unanswered(lines, held, deposits)              the current questionnaires that still have a question with no answer (ADR 0025, D3)
    activity(card, read, cycles, now)              what a card is doing now (ADR 0023), its board's cycles weighing what `ActivityFacts`
                                                   gathers (card 234: pure, handed what `Activity.activities` read)
    read(lines, cards, names, words)               the lines as a person reads them: each with its card, its state, who wrote it,
                                                   a declared kind's label
    lines(lines, cards, names, words, held)        the same, in the module Journal's form (`Line`, ADR 0070): its role, weight and tone,
                                                   the rank and end of its state, a deposit's file; what `Cards.reader` reads with
    WEIGHED                                        the core's kinds of line a board reads on its page (it adds, to know what
                                                   waits, the kinds of an answer: `Rules.cards.weighed`)

A **version** of a type of artifact is its deposits since the last decision taken on that type (a decision whose `on` holds it): the
decision closes it, the next deposit opens the next one. An answer is to a question of a questionnaire's deposit; the last one counts, and it stands on
the later deposits of its type while its question keeps its print."""

from __future__ import annotations

import json
from collections import Counter
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from statistics import median
from typing import Any, Literal, cast

from debussy.agent import AgentPersona
from debussy.artifact import (
    AnswerView,
    Artifact,
    ArtifactType,
    ArtifactView,
    CommentView,
    Mark,
    NodeState,
    Version,
    Zone,
    address,
    answers_kept,
    applicable,
    proofs,
    shelves,
    undeclared,
    video_named,
)
from debussy.card import boxes
from debussy.card import measure as ms
from debussy.card import timeline as tl
from debussy.card.board import WORD
from debussy.card.model import (
    ANCHOR_MAX,
    CardEntry,
    Choice,
    EntryKind,
    Job,
    Lent,
    Reply,
    agents_at_work,
    brief_files,
    clipped,
    file_refs,
    in_order,
    job_since,
    number,
    owner,
    participants,
    pictured,
    running,
    stop_told,
)
from debussy.card.proposals import Earlier, carried, earlier, standing
from debussy.card.views import (
    AgentAtWork,
    ArtifactGroup,
    ArtifactsOfType,
    AwaitedView,
    CardActivity,
    CardJob,
    CardMeasure,
    CourseDecision,
    CourseStage,
    CourseStep,
    DecisionTaken,
    DepositCount,
    DiffComment,
    Frame,
    JournalLine,
    MeasureFigure,
    MeasureRow,
    OutdatedAnchor,
    QualityHot,
    QualityPoint,
    QualityTrend,
    RangeSignal,
    UsualPoint,
    UsualView,
    VersionView,
    Visit,
    WaitingLine,
)
from debussy.cycle import (
    ArtifactTypeView,
    Blocker,
    Child,
    ColumnView,
    Cycles,
    DecisionShape,
    DecisionView,
    Facts,
    Gap,
    HeldView,
    Line,
    StageShape,
    Targets,
    Usual,
    WaitedOn,
    WaitingView,
    Works,
    fold,
)
from debussy.cycle import Wait as CycleWait
from debussy.git import FilePatch, locate
from debussy.journal import End, Entry, FileRef, Role, Tone, Weight
from debussy.journal import Line as Read  # by name: `Line` is the Cycle's
from debussy.kernel import clock
from debussy.kernel.caller import Caller, is_director, key, shown
from debussy.kernel.errors import invalid
from debussy.kernel.usual import UsualRange
from debussy.kernel.views import UsualRangeView

OFF_BOARD = (
    "off-board",
    "Hors du board",
)

WEIGHED: tuple[EntryKind, ...] = ("artifact", "comment", "decision", "demand", "reply", "state", "told")
PROTOTYPE_ANSWER = "prototype-answer"  # a kind its type declares, which `_interactive` reads like a reply: a board's page must weigh it too


ROLES: Mapping[str, Role] = {
    "created": "opens",
    "state": "moves",
    "type": "edits",
    "renamed": "edits",
    "theme": "edits",
    "lot": "edits",
    "archived": "holds",
    "unarchived": "holds",
    "paused": "holds",
    "resumed": "holds",
    "recap": "keeps",
    "pruned": "keeps",
    "artifact": "attaches",
    "progress": "reports",
    "decision": "judges",
    "demand": "asks",
    "reply": "answers",
    "closing": "closes",
    "comment": "says",
    "told": "says",
    "staged": "hands",
    "branch": "edits",
    "walk": "keeps",  # never `judges`: that sets a verdict's pill and the episode's type
}
TRACES = ("artifact", "progress")


TITLED: tuple[EntryKind, ...] = ("created", "renamed")


CHOSEN_AT_ARMING = "choisi à l'armement"
GATE = ("decision", "state", "artifact", "demand", "reply")


FREE = "free:"  # the prefix of a free deposit's type: a word no declared type can carry, `WORD` forbids the colon


def walked(lines: Iterable[Entry]) -> list[str]:
    """The prints of the steps validated: for each print, its last line `walk` says whether it is (`on` is "1"), in the order they were first walked."""
    last = {e.data["print"]: e.data.get("on") == "1" for e in lines if e.kind == "walk" and "print" in e.data}
    return [p for p, on in last.items() if on]


def is_free(type: str) -> bool:
    """Whether `type` is a free deposit's: the prefix `free:`, whatever follows."""
    return type.startswith(FREE)


def type_label(labels: Mapping[str, str], type: str) -> str:
    """What a person reads of an artifact's type (ADR 0076): the board's label; a free deposit's own word (`free:road-note`: « Road note »);
    else the type itself, one its board no longer declares."""
    if type in labels or not is_free(type):
        return labels.get(type, type)
    word = type[len(FREE) :].replace("-", " ").replace("_", " ").strip()
    return word[:1].upper() + word[1:] or type


def free_type(type: str, link: bool) -> ArtifactTypeView | None:
    """The type of a free deposit `free:<word>`, a link when `link`, else a file; none for a type without the prefix (the board's to
    declare). The word follows the rule of a declared type's, or it is refused `ARTIFACT`. Never interactive, no recipe, no plan."""
    if not is_free(type):
        return None
    if not WORD.fullmatch(type[len(FREE) :]):
        raise invalid("ARTIFACT", f"{type!r} : après « {FREE} », un mot (minuscules, chiffres, - et _, 40 caractères au plus)")
    return ArtifactTypeView(id=type, label=type_label({}, type), form=undeclared(link), optional=True)


def undeclared_form(held: Iterable[Artifact]) -> str:
    """The form of a type the board does not declare, read on what was deposited under it: a link when its last deposit has an address
    and no file, else a file."""
    last = max(held, key=lambda a: a.place, default=None)
    return undeclared(bool(last and last.deposit.url and not last.deposit.file))


def changes_gate(line: Entry) -> bool:
    """Whether `line` changes the gate of a decision: one of the core's `GATE` kinds, or a line of the Director that names the line it
    answers (`to`: the board's answer to a question, whatever its kind). A free deposit (card 340) is a line of the `artifact` kind that
    belongs to no gate. A progress, a comment, a message, a closing word, a life line, a question and what any other writes in answer
    to a line answer nothing the Director decides on: a decision taken before them stands."""
    if line.kind == "artifact" and is_free(str(line.data.get("type", ""))):
        return False
    return line.kind in GATE or (bool(answered(line)) and is_director(line.actor))


def gate(lines: Iterable[Entry]) -> int:
    """The place of the last line that changes the gate (0: none): a decision read up to that place, or after, is taken on what is there."""
    return max((e.id for e in lines if e.id is not None and changes_gate(e)), default=0)


def titled(lines: Iterable[Entry]) -> Entry | None:
    """The line that gave the card its title now: the last of its `created` and `renamed` lines."""
    return next((e for e in reversed(list(lines)) if e.kind in TITLED), None)


def directors(line: Entry | None) -> bool:
    """Whether the field a line last set (a theme, a lot) is one the Director gave: that line is his. Only he changes it."""
    return line is not None and is_director(line.actor)


def provisional(line: Entry | None) -> bool:
    """Whether the title was derived from the brief and nobody gave it since: a `created` line whose data says `provisional`."""
    return line is not None and line.kind == "created" and bool(line.data.get("provisional"))


def directors_title(line: Entry | None) -> bool:
    """Whether the title is one the Director gave (at its creation, with the pencil, or with `annotate`): the line is the Director's
    and is not provisional. Only the Director changes it."""
    return line is not None and is_director(line.actor) and not provisional(line)


@dataclass(frozen=True)
class Words:
    """What a card's board and its type declare now, as the journal reads it: the board's states (in order, with their labels) and the
    columns that group them (its course's big steps), the type's types of artifact (in order, with their label, group and form), what each of its decisions is taken on, and the kinds of line
    its journal takes (ADR 0022), by their labels. A word they do not declare (any more) is shown as it is."""

    states: Mapping[str, str] = field(default_factory=dict)
    columns: Sequence[ColumnView] = ()
    types: Sequence[ArtifactTypeView] = ()
    decisions: Mapping[str, tuple[str, ...]] = field(default_factory=dict)
    kinds: Mapping[str, str] = field(default_factory=dict)
    answers: Mapping[str, str] = field(default_factory=dict)
    ends: Mapping[str, str] = field(default_factory=dict)
    director_asks: frozenset[str] = frozenset()

    recipes: Mapping[str, str] = field(default_factory=dict)
    board: str = ""  # its name

    @property
    def artifacts(self) -> dict[str, str]:
        return {t.id: t.label for t in self.types}


def deposit(card: int, at: str, actor: Caller, name: str, type: str, state: str, made: Mapping[str, str] = {}) -> Entry:
    """The line of a file or a link deposited on a card as an artifact, the event (ADR 0060, D1): `name`, the name it was deposited with
    (a link's title), and its type, which the board folds; what it holds is its row in the module Artefact's table, at its place. `made`: when a recipe produced it
    (ADR 0099), its `recipe`, `job` and `commit`."""
    return Entry(owner(card), at, actor, "artifact", name, data={"type": type, **made}, state=state)


def attached(files: Sequence[str]) -> dict[str, str]:
    """What a line adds to its data when files went with its text: their names in the card's media, one per line (ADR 0080)."""
    return {"attached": "\n".join(files)} if files else {}


def decision(card: int, at: str, actor: Caller, text: str, c: Choice, state: str, seen: int, files: Sequence[str] = ()) -> Entry:
    """The line of a decision taken on a card: `text`, the decision and its option in words, as the board names them now, and the place
    of the last line the Director had read (`seen`)."""
    data = {
        "decision": c.decision,
        "option": c.option,
        "note": c.note,
        "green": "1" if c.green else "",
        "seen": str(seen),
        **attached(files),
    }
    return Entry(owner(card), at, actor, "decision", text, data=data, state=state)


def demand(card: int, at: str, actor: Caller, text: str, to: str, required: Sequence[str], optional: Sequence[str], state: str) -> Entry:
    """The line of a demand: `text`, the step it aims at (`to`) and the artifacts asked of it in words; the types required and optional,
    each a list of words separated by spaces, as the board folds them."""
    data = {"for": to, "required": " ".join(required), "optional": " ".join(optional)}
    return Entry(owner(card), at, actor, "demand", text, data=data, state=state)


def answer(card: int, at: str, actor: Caller, text: str, r: Reply, state: str) -> Entry:
    """The line of a question answered (its kind: `reply`): `text`, the question and the answer in words."""
    data = {"artifact": str(r.artifact), "question": r.question, "option": r.option, "note": r.note}
    return Entry(owner(card), at, actor, "reply", text, data=data, state=state)


def closing(card: int, at: str, actor: Caller, text: str, state: str, files: Sequence[str] = ()) -> Entry:
    """The line of the closing word that comes with a batch of answers (its kind: `closing`): `text`, the word, and the files of the send."""
    return Entry(owner(card), at, actor, "closing", text, data=attached(files), state=state)


def written(
    card: int, at: str, actor: Caller, kind: str, text: str, to: int, state: str, data: Mapping[str, str] = {}, files: Sequence[str] = ()
) -> Entry:
    """The line of a kind its card's type declares: `text`; `to`, the place of the line it answers (0: none); `data`, what the core
    adds to a line of its own (a `watch` line's keeper, try and stop)."""
    return Entry(owner(card), at, actor, kind, text, data={**({"to": str(to)} if to else {}), **data, **attached(files)}, state=state)


def chosen(e: Entry) -> Choice:
    x = e.data
    return Choice(decision=x["decision"], option=x["option"], note=x.get("note", ""), green=bool(x.get("green")))


def replied(e: Entry) -> Reply:
    x = e.data
    return Reply(artifact=int(x["artifact"]), question=x["question"], option=x.get("option", ""), note=x.get("note", ""))


def answered(e: Entry) -> int:
    """The place of the line a line answers (0: it answers none)."""
    return int(e.data.get("to") or 0)


@dataclass(frozen=True)
class Spot:
    """The lines of the card's diff a comment is made on (`line` 0: the file itself): the file, the number of the first (`line`) and last (`end`, `line` for one) on
    `side`, their text (`anchor`) and the branch's last commit when it was made, so that the comment stays readable when the diff moves."""

    path: str
    line: int
    side: Literal["new", "old"]
    anchor: str
    commit: str
    end: int


def commented(
    card: int,
    at: str,
    actor: Caller,
    text: str,
    artifact: int,
    mark: Mark | None,
    state: str,
    line: int = 0,
    anchor: str = "",
    box: str = "",
    files: Sequence[str] = (),
    end: int = 0,
    name: str = "",
    zone: Zone | None = None,
    said: str = "",
    frame: Frame | None = None,
    excerpt: str = "",
    nth: int = 1,
) -> Entry:
    """The line of a comment on an artifact (its kind: `comment`): `text` (empty on a bare mark), `mark` its mark (`conform` or `adjust`; the key is absent with none, and a line
    written before as `validated: "1"` reads `conform`);
    `artifact`, its line; `line`, the line of its file the comment is made on (0: the artifact as a whole) and `anchor` that line's
    text, which keeps the comment readable when the file is pruned; `end`, the last line of a range (written only when it is past
    `line`); `box`, the box of a dag it is made on. On a line it reads like the diff's, `name:line : comment` or `name:line-end : comment`,
    the comment alone in `comment`; an older line reads as its text. `zone`, the place of a capture it is made on (ADR 0033, card 184):
    written as `zone` (`Zone.text`) and the comment alone in `comment`, the line reading as `said`, which says the capture and where."""
    data = {
        "artifact": str(artifact),
        **({"box": box} if box else {}),
        **({"mark": mark} if mark else {}),
        **({"zone": zone.text, "comment": text} if zone else {}),
        **({"frame": frame.text} if zone and frame else {}),
        **({"line": str(line), "anchor": anchor} if line else {}),
        **({"excerpt": excerpt} if line and excerpt.strip() else {}),
        **({"nth": str(nth)} if line and excerpt.strip() and nth > 1 else {}),
        **({"end_line": str(end)} if end > line > 0 else {}),
        **attached(files),
    }
    if zone:
        text = said
    elif line:
        data["comment"] = text
        words = ", ".join(w for w in (LINE_MARKS.get(mark or "", ""), text) if w)
        text = f"{name}:{span(line, end)}{_on(excerpt, nth)} : {words}"
    elif name:
        data["comment"] = text
        text = f"{name} : {text}"
    return Entry(owner(card), at, actor, "comment", text, data=data, state=state)


def _on(excerpt: str, nth: int = 1) -> str:
    """` sur « words »` (runs of blanks squeezed to one), or nothing for a blank excerpt: the words a line comment is on, and
    ` (2e occurrence)` past the first (card 524)."""
    words = " ".join(excerpt.split())
    rank = f" ({nth}e occurrence)" if nth > 1 else ""
    return f" sur « {words} »{rank}" if words else ""


def span(line: int, end: int = 0) -> str:
    """`line`, or `line-end` for a range."""
    return f"{line}-{end}" if end > line else str(line)


def source_lines(text: str) -> list[str]:
    """The lines of a file's text, numbered from 1 by their place: what a comment's `line` counts, to serve a file and to check a comment."""
    return text.splitlines()


LINE_MARKS = {"conform": "validée", "adjust": "invalidée"}


def line_said(
    name: str,
    line: int,
    anchor: str,
    text: str,
    end: int = 0,
    mark: Mark | None = None,
    marker: str = "",
    recall: tuple[int, Mark] | None = None,
    excerpt: str = "",
    nth: int = 1,
) -> str:
    """What the handler is told of a comment on a line, or a range of lines, of a file (the anchor is the first line's): its mark
    in words (`LINE_MARKS`) and its text, either alone or both; `marker`, the `Pn` the first line carries, is cited after the line;
    `recall`, the version and mark the proposal had before, said when it differs from this mark."""
    words = ", ".join(w for w in (LINE_MARKS.get(mark or "", ""), f"« {text} »" if text else "") if w)
    cited = f" [{marker}]" if marker else ""
    back = f" (v{recall[0]} : {LINE_MARKS[recall[1]]})" if recall and recall[1] != mark else ""
    return f"{name} {'lignes' if end > line else 'ligne'} {span(line, end)}{cited} (« {anchor} »){_on(excerpt, nth)} : {words}{back}"


ADJUST_NOTE = (
    "À ajuster : ces écrans ne tiennent pas l'attendu ou la note. Redéposer au nouveau commit ouvre une nouvelle version ; "
    "un dépôt partiel y laisse manquer les écrans conformes."
)
ADJUST_STILL = "Ce n'est pas un verdict : la carte ne bouge pas."
ADJUST_TOLD = f"{ADJUST_NOTE} {ADJUST_STILL}"  # what the handler is told once, at the end of a message that holds an `adjust`: a statement, no order (ADR 0017, A12)


def mark_said(key: str, config: str, commit: str, mark: Mark | None, expect: str, text: str) -> str:
    """What the handler is told of a comment on a capture: its key and config, its commit, its mark (an `adjust` says what was expected,
    when the capture says) and the text."""
    said = {"conform": "conforme", "adjust": "à ajuster"}.get(mark or "", "")
    if mark == "adjust" and expect:
        said += f" — attendu : « {expect} »"
    words = ", ".join(w for w in (said, f"« {text} »" if text else "") if w)
    where = " · ".join(w for w in (key, config) if w)
    return f"{where} ({commit[:7] or 'sans commit'}) : {words}"


def zone_place(zone: Zone) -> str:
    """Where a zone is, in proportions: `zone 34-58 % x 12-20 %`, or `point 34 % x 12 %` (an en dash and a multiplication sign)."""

    def pct(v: float) -> int:
        return round(v * 100)

    if zone.w == 0 and zone.h == 0:
        return f"point {pct(zone.x)} % \u00d7 {pct(zone.y)} %"
    return f"zone {pct(zone.x)}\u2013{pct(zone.x + zone.w)} % \u00d7 {pct(zone.y)}\u2013{pct(zone.y + zone.h)} %"


def zone_where(zone: Zone, side: str) -> str:
    """Where a zone of a capture is, as a line and a message say it: the side of the capture, then its place (`zone_place`)."""
    side_said = {"before": "avant", "after": "après"}.get(side, side)
    return f"{side_said}, {zone_place(zone)}"


def zone_said(key: str, config: str, commit: str, side: str, zone: Zone, text: str, quote: bool = True) -> str:
    """What a comment on a zone of a capture says: its key and config, its commit, its side and place, and the text (in « » for the
    handler's message, bare for the journal's line)."""
    where = " · ".join(w for w in (key, config) if w)
    return f"{where} ({commit[:7] or 'sans commit'}), {zone_where(zone, side)} : {f'« {text} »' if quote else text}"


def frame_said(name: str, version: int, frame: Frame | None, zone: Zone, text: str, quote: bool = True) -> str:
    """What a comment on a zone of a prototype says: its file name and version, the frame's size when known, the place and the text
    (in « » for the handler's message, bare for the journal's line)."""
    size = f", cadre {frame.w} \u00d7 {frame.h} px" if frame else ""
    return f"{name} (v{version}){size}, {zone_place(zone)} : {f'« {text} »' if quote else text}"


def whole_said(name: str, url: str, text: str) -> str:
    """What the handler is told of a comment on an artifact as a whole: its name (and its address, for a link)."""
    return f"{name}{f' ({url})' if url else ''} : « {text} »"


def measured(card: int, at: str, actor: Caller, m: ms.Measure, state: str) -> Entry:
    """The line of the card's measure (its kind: `measured`), its text what `measure.said` says. Its data keeps the figures, the commit, the
    tree's state, the base and the files touched, which the card's views and its board's trend read back with `measurement`."""
    data = {"commit": m.commit, "dirty": "1" if m.dirty else "", "base": m.base}
    for k in ms.KINDS:
        data |= {f"{k}_lines": str(m.lines[k]), f"{k}_added": str(m.added[k]), f"{k}_removed": str(m.removed[k])}
    data["p95"] = json.dumps(m.p95, separators=(",", ":"))
    data["top5"] = json.dumps(m.top5, separators=(",", ":"))
    data["files"] = json.dumps([[t.path, t.kind, t.lines, t.added, t.removed] for t in m.files], separators=(",", ":"))
    data |= {"report": json.dumps(m.report, separators=(",", ":"), sort_keys=True), "unreadable": "1" if m.unreadable else ""}
    data |= {"deltas": json.dumps(m.deltas, separators=(",", ":"), sort_keys=True), "hot": json.dumps(m.hot, separators=(",", ":"))}
    data["hot_share"] = str(m.hot_share)
    data |= {"suite": m.suite, "reference": str(m.reference) if m.reference is not None else ""}
    if m.usual:  # the ranges at that moment, frozen; a line written before them has no key
        data["usual"] = json.dumps({k: [r.low, r.high, r.n] for k, r in m.usual.items()}, separators=(",", ":"), sort_keys=True)
    if m.structure is not None:  # a line written before `structure` was kept, or from a report without it, has no key
        data["structure"] = json.dumps(ms.structure_data(m.structure), separators=(",", ":"), sort_keys=True)
    return Entry(owner(card), at, actor, "measured", ms.said(m), data=data, state=state)


def measurement(e: Entry) -> ms.Measure:
    """The measure a `measured` line holds."""
    x = e.data
    return ms.Measure(
        x.get("commit", ""),
        x.get("dirty") == "1",
        x.get("base", ""),
        tuple(ms.Touched(p, k, n, a, r) for p, k, n, a, r in json.loads(x.get("files", "[]"))),
        {k: int(x.get(f"{k}_lines", 0)) for k in ms.KINDS},
        {k: int(x.get(f"{k}_added", 0)) for k in ms.KINDS},
        {k: int(x.get(f"{k}_removed", 0)) for k in ms.KINDS},
        json.loads(x.get("p95", "{}")),
        json.loads(x.get("top5", "{}")),
        json.loads(x.get("report", "{}")),  # a line written before the report has none
        x.get("unreadable") == "1",
        json.loads(x.get("deltas", "{}")),  # a line written before the reference has none
        tuple((p, n, lines) for p, n, lines in json.loads(x.get("hot", "[]"))),
        float(x.get("hot_share", "0")),
        "fast" if x.get("suite") == "fast" else "full" if x.get("suite") == "full" else "",  # before it: no suite, "" (not recorded)
        int(x["reference"]) if x.get("reference") else None,
        {
            k: UsualRange(low, high, n) for k, (low, high, n) in json.loads(x.get("usual", "{}")).items()
        },  # none for a line written before `usual` was kept
        ms.read_structure(json.loads(x["structure"])) if x.get("structure") else None,  # none before `structure` was kept
    )


def measure_rows(m: ms.Measure, targets: Targets | None = None) -> list[MeasureRow]:
    """The eight metrics of a measure, in their fixed order, each with its two readings (the card's, the repository's); None where the
    measure does not give one. The lines are the core's own; coverage, complexity and debts are the repository's
    report's, shown by the names `ms.REPORTED` gives each. With the board's `targets`, each tracked figure is read against its range (card 262)."""
    rows = {k: MeasureRow(metric=k) for k in ms.METRICS}
    big = set(ms.grown(m))
    ratio = {"ratio": round(m.lines["test"] / m.lines["source"], 2)} if m.lines["source"] else {}
    rows["lines"] = MeasureRow(
        metric="lines",
        card=_figures({f"{k}_{w}": getattr(m, w)[k] for k in ms.KINDS for w in ("added", "removed")}),
        repo=_figures({**{f"{k}": m.lines[k] for k in ms.KINDS}, **ratio}),
    )
    rows["concentration"] = MeasureRow(
        metric="concentration",
        card=_figures({f"{k}_grown": sum(1 for t in m.files if t.path in big and t.kind == k) for k in ms.KINDS if k in m.p95}) or None,
        repo=_figures({f"{k}_{w}": v[k] for k in ms.KINDS for w, v in (("p95", m.p95), ("top5", m.top5)) if k in v}) or None,
        files=list(big),
    )
    spots = [p for p, _, _ in m.hot if any(t.path == p for t in m.files)]
    rows["hotspots"] = MeasureRow(
        metric="hotspots",
        card=_figures({"touched": len(spots)}) if m.hot else None,
        repo=_figures({"top5_share": m.hot_share}) if m.hot else None,
        files=spots,
    )
    for metric, (card, repo) in ms.REPORTED.items():
        rows[metric] = MeasureRow(metric=metric, card=_reported(m, metric, card), repo=_reported(m, metric, repo))
    rows["structure"] = MeasureRow(metric="structure", card=_moved(m))  # a move against the merge-base: no reference, no repo reading
    if times := _timed(m):
        rows["tests"].repo = [*(rows["tests"].repo or []), *times]
    for metric, row in rows.items():
        if found := [f for f in row.repo or [] if f"{metric}.{f.name}" in m.deltas or f.name in m.deltas]:
            row.card = [*(row.card or []), *(MeasureFigure(name=f"{f.name}_delta", value=_delta(m, metric, f.name)) for f in found)]
    for metric, head in ms.heads(m).items():
        rows[metric].head, rows[metric].reads, rows[metric].why = head.value, head.reads, head.why
    for name, r in m.usual.items():
        if name in rows:
            rows[name].usual = UsualRangeView(low=r.low, high=r.high, n=r.n)
    for row in rows.values():
        row.state = "absent" if row.reads == "absent" else "plain"
    for name, row in rows.items():
        if targets is not None and (read := targets.read(name, row.head, m.usual.get(name))):
            row.out, row.delta, row.side, row.source = read.out, read.delta, read.side, read.source
            row.state = "out" if read.status == "out" else "in" if read.status == "within" else "short"
            if read.source == "target":
                row.usual = UsualRangeView(low=read.low, high=read.high, n=0)
    return list(rows.values())


def card_measure(e: Entry, targets: Targets | None = None) -> CardMeasure:
    """The last measure of a card as its page shows it: where it comes from (when its line was written, the commit, whether the tree held
    more than it, the suite and the reference, as `measurement` reads them), then its eight metrics."""
    m = measurement(e)
    given = any(not name.startswith(ms.TIME) for name in m.report)  # the durations the CLI adds are no report
    return CardMeasure(
        at=e.at,
        commit=m.commit[:7],
        dirty=m.dirty,
        suite=m.suite,
        reference=m.reference,
        based=bool(m.base),
        report="unreadable" if m.unreadable else "given" if given else "none",
        rows=measure_rows(m, targets),
    )


def outside(measure: CardMeasure | None, gaps: Sequence[Gap]) -> list[ms.Tracked]:
    """The figures of a card that are out of their range, by name, in the order a card shows them: the targets it is over, then the tracked
    figures of its last measure that Cycle says are `out`. What a tile and a list name; `signal` counts them."""
    names = {g.measure for g in gaps if g.over} | {r.metric for r in (measure.rows if measure else []) if r.side is not None and r.out}
    return [t for t in ms.TRACKABLE if t in names]


def signal(measure: CardMeasure | None, gaps: Sequence[Gap]) -> RangeSignal:
    """How many figures of a card are out of their range, the one count the rail and the tab both tell (card 262): the tracked figures
    of its last measure that Cycle says are `out` and the targets (cost, lead, stay) it is over, among those read. A tracked figure with
    no range yet is `unranged`, `n` the fewest values behind one. Nothing is compared here: Cycle decided each one."""
    rows = [r for r in (measure.rows if measure else []) if r.side is not None]
    bare = [r for r in rows if r.state == "short"]
    return RangeSignal(
        out=(out := len(outside(measure, gaps))),
        of=(of := len(rows) + len(gaps)),
        others=of - out,
        outside=out > 0,
        within=of > 0 and out == 0 and not bare,
        unranged=len(bare),
        n=min((r.usual.n if r.usual else 0 for r in bare), default=0),
    )


def quality(board: str, ended: Sequence[tuple[CardEntry, Entry]], durations: Sequence[float]) -> QualityTrend:
    """A board's trend: a point per card that ended in success (with the line holding its final measure), the oldest end first, the five
    hot spots of the last point, and the median of the durations given (seconds). The figures are the ones a card's page shows as the
    repository's, so that the two never differ."""
    points, hot, share = [], [], 0.0
    for c, e in sorted(ended, key=lambda x: (x[0].state_at, x[0].id))[-ms.WINDOW :]:
        m = measurement(e)
        points.append(QualityPoint(card=c.id, at=c.state_at, commit=m.commit, values=_repo_values(m)))
        hot, share = [QualityHot(path=p, cards=n, lines=n_lines) for p, n, n_lines in m.hot], m.hot_share
    return QualityTrend(
        board=board, points=points, hot=hot, hot_share=share, time_median_s=round(median(durations), 1) if durations else None
    )


def tracked(
    u: Usual,
    suite: Literal["fast", "full", ""],
    learned: UsualRange | None,
    ended: Sequence[tuple[CardEntry, Entry]],
    same: Sequence[tuple[CardEntry, Entry]],
) -> UsualView:
    """A figure the board tracks, with its trend (card 261): its band now (the `learned` range of the next measure, or the fixed target,
    with no history behind it) and its points, the oldest end first, counted when among the thirty most recent of `same`, the
    measures of the board's suite, that gave the figure. The cost, the lead and the stay have neither band nor points here."""
    named = UsualView(name=u.name, side=u.side, low=u.low, high=u.high, suite=suite)  # type: ignore[arg-type]
    if u.name not in ms.METRICS:
        return named
    gave = [c.id for c, line in same if u.name in ms.figures(measurement(line))]
    fixed = u.low is not None or u.high is not None
    counted = set(
        gave if fixed else gave[: learned.n] if learned else ()
    )  # a fixed target counts its suite whole; a learned band, what it was drawn from
    points = [
        UsualPoint(card=c.id, at=c.state_at, value=figs[u.name], counted=c.id in counted)
        for c, line in sorted(ended, key=lambda x: (x[0].state_at, x[0].id))
        if u.name in (figs := ms.figures(measurement(line)))
    ]
    if u.low is not None or u.high is not None:
        band = UsualRangeView(low=u.low, high=u.high, n=0)
    else:
        band = UsualRangeView(low=learned.low, high=learned.high, n=learned.n) if learned else UsualRangeView()
    return named.model_copy(update={"range": band, "points": points})


def _repo_values(m: ms.Measure) -> dict[str, int | float]:
    return {f"{r.metric}.{f.name}": f.value for r in measure_rows(m) for f in r.repo or []}


def _reported(m: ms.Measure, metric: str, figures: Sequence[str]) -> list[MeasureFigure] | None:
    """The figures of a metric the report gives, in the order of the vocabulary; None when it gives none."""
    found = {f: m.report[f"{metric}.{f}"] for f in figures if f"{metric}.{f}" in m.report}
    return _figures(found) if found else None


def _moved(m: ms.Measure) -> list[MeasureFigure] | None:
    """What the report says the branch moved of the structure and that is not zero: `deps`, `edges`, then each interface; [] when it gave
    those figures and none moved, None when it gave none."""
    given = {n[len(ms.STRUCTURE) :]: v for n, v in m.report.items() if n.startswith(ms.STRUCTURE)}
    order = sorted(given, key=lambda n: (("deps", "edges").index(n) if n in ("deps", "edges") else 2, n))
    return _figures({n: given[n] for n in order if given[n]}) if given else None


def _delta(m: ms.Measure, metric: str, figure: str) -> int | float:
    return m.deltas[f"{metric}.{figure}"] if f"{metric}.{figure}" in m.deltas else m.deltas[figure]


def _timed(m: ms.Measure) -> list[MeasureFigure]:
    """The durations of the measure (`time.total`, then each step's), in seconds; none when the CLI gave none."""
    found = sorted((n, v) for n, v in m.report.items() if n.startswith(ms.TIME))
    return _figures(dict(sorted(found, key=lambda x: x[0] != f"{ms.TIME}total")))


def _figures(named: Mapping[str, int | float]) -> list[MeasureFigure]:
    return [MeasureFigure(name=n, value=v) for n, v in named.items()]


def branch_declared(card: int, at: str, actor: Caller, repository: str, head: str, base: str, state: str) -> Entry:
    """The line a card's declaration of a repository's head and base is (its kind: `branch`), `repository : base ← head`."""
    text = f"{repository or 'dépôt'} : {base or 'base non déclarée'} ← {head}"
    return Entry(owner(card), at, actor, "branch", text, data={"repository": repository, "head": head, "base": base}, state=state)


def declared(lines: Iterable[Entry]) -> dict[str, tuple[str, str]]:
    """The head and base each repository was declared, by its id: the last `branch` line of a repository wins, whole."""
    return {e.data["repository"]: (e.data["head"], e.data["base"]) for e in lines if e.kind == "branch" and "head" in e.data}


def diff_commented(
    card: int, at: str, actor: Caller, text: str, spot: Spot, state: str, files: Sequence[str] = (), on_pull: int = 0
) -> Entry:
    """The line of a comment on lines of the diff (its kind: `comment`): it reads `path:line : comment`, or `path:line-end : comment` for
    a range, its comment alone in `comment`; `end_line` is written only for a range, `on_pull` (card 319) only when a pull request was read:
    the artifact of the one its file's repository was read on. A comment on the file (`line` 0) reads `path : comment` and carries no
    `line`, `side` or `anchor`: only its `commit`."""
    if spot.line == 0:
        data = {"path": spot.path, "commit": spot.commit, **attached(files)}
        if on_pull > 0:
            data["on_pull"] = str(on_pull)
        return Entry(owner(card), at, actor, "comment", f"{_where(spot)} : {text}", data={**data, "comment": text}, state=state)
    data = {"path": spot.path, "line": str(spot.line), "side": spot.side, "anchor": spot.anchor, "commit": spot.commit, **attached(files)}
    if spot.end > spot.line:
        data["end_line"] = str(spot.end)
    if on_pull > 0:
        data["on_pull"] = str(on_pull)
    return Entry(owner(card), at, actor, "comment", f"{_where(spot)} : {text}", data={**data, "comment": text}, state=state)


def _removed(spot: Spot) -> str:
    """What a message says of a comment on removed lines: nothing for the new side."""
    if spot.side == "new":
        return ""
    return " (lignes supprimées)" if spot.end > spot.line else " (ligne supprimée)"


def _where(spot: Spot) -> str:
    """`path:line`, `path:line-end` for a range, the path alone for the file."""
    if spot.line == 0:
        return spot.path
    return f"{spot.path}:{spot.line}" + (f"-{spot.end}" if spot.end > spot.line else "")


def anchor(texts: Iterable[str]) -> str:
    """The anchor of a comment: the text of the line (or lines) it is made on, joined by newlines, kept to `ANCHOR_MAX`."""
    return "\n".join(texts)[:ANCHOR_MAX]


def outdated(files: Sequence[FilePatch], path: str, side: str, first: int, last: int, seen: str) -> bool:
    """Whether lines anchored by `seen` (their text when the anchor was made) are no longer what the diff holds at `path`, `side`,
    `first` to `last`: gone, or changed. The one rule of a review comment and of a walkthrough's anchor."""
    here = locate(list(files), path, "new" if side == "new" else "old", first, last)
    return here is None or anchor(r.text for r in here[1]) != seen


def outdated_anchors(held: Mapping[int, Artifact], files: Sequence[FilePatch]) -> list[OutdatedAnchor]:
    """The anchors of the walkthroughs the card holds (each artifact that carries steps) that the diff no longer says as they were
    deposited (`outdated`), by artifact, step and anchor, in order."""
    return [
        OutdatedAnchor(artifact=n, step=i, anchor=k)
        for n, a in sorted(held.items())
        for i, step in enumerate(a.deposit.steps, 1)
        for k, x in enumerate(step.anchors, 1)
        if outdated(files, x.path, x.side, x.line, x.end, x.text)
    ]


def reviews(
    lines: Iterable[Entry],
    files: Sequence[FilePatch],
    names: Mapping[str, str],
    on: Mapping[str, int] = {},
    named: Callable[[int], int] = int,
) -> dict[str, list[DiffComment]]:
    """The comments made on lines of the diff, by file, in the journal's order. One whose line is no longer in the diff (the branch
    moved) is `outdated`; one whose file is no longer in it is not shown here (it stays in the journal). One that says the pull request
    it was written on (`on_pull`, an artifact, named through `named` to the last deposit of its address: a pull request deposited again is the same one) is shown only when `on` says that file was read on it; one that says none (written before card 319) is shown as it was."""
    found: dict[str, list[DiffComment]] = {f.path: [] for f in files}
    for e in lines:
        if e.kind != "comment" or "path" not in e.data or e.data["path"] not in found:
            continue
        x = e.data
        if "on_pull" in x and on.get(x["path"], 0) != named(int(x["on_pull"])):
            continue
        if "line" not in x:
            found[x["path"]].append(
                DiffComment(
                    line=0,
                    end_line=0,
                    side="new",
                    text=x["comment"],
                    at=e.at,
                    actor=key(e.actor),
                    actor_name=shown(e.actor, names),
                    anchor="",
                    outdated=False,
                )
            )
            continue
        side = x["side"]
        first, last = int(x["line"]), int(x.get("end_line") or x["line"])
        moved = outdated(files, x["path"], side, first, last, x["anchor"])
        found[x["path"]].append(
            DiffComment(
                line=first,
                end_line=last,
                side="new" if side == "new" else "old",
                text=x["comment"],
                at=e.at,
                actor=key(e.actor),
                actor_name=shown(e.actor, names),
                anchor=x["anchor"],
                outdated=moved,
            )
        )
    return found


def for_review(
    card: int, lines: Sequence[Entry], files: Sequence[FilePatch], prefix: str
) -> tuple[list[tuple[str, int, int, str, str]], str]:
    """What a publication of `lines` (the comments `unpublished` found, card 545) says on a pull request whose diff, read at its head, is
    `files` (named without `prefix`, the id of a repository that is not the default one): those whose lines are in it, unmoved, go on
    their lines `(path, first, last, side, text)`, the text ending with `(pièce jointe restée dans Debussy)` when it had files; the others (a file comment, a line the branch moved from, a file the diff no longer
    holds) go in the body, each as `path:10-14 (« its first line ») : text`, `(pièce jointe restée dans Debussy)` after a text that had files."""
    placed, rest = [], []
    for e in lines:
        x = e.data
        path = x["path"].removeprefix(f"{prefix}/") if prefix else x["path"]
        text = x["comment"]
        kept = " (pièce jointe restée dans Debussy)" if x.get("attached") else ""
        first = int(x.get("line") or 0)
        last = int(x.get("end_line") or first)
        if first and not outdated(files, path, x["side"], first, last, x["anchor"]):
            placed.append((x["path"], first, last, "new" if x["side"] == "new" else "old", text + (f"\n\n{kept.strip()}" if kept else "")))
            continue
        where = x["path"] + (f":{first}" + (f"-{last}" if last > first else "") if first else "")
        quoted = f" (« {x['anchor'].splitlines()[0][:80]} »)" if first and x["anchor"].strip() else ""
        rest.append(f"- {where}{quoted} : {text}" + kept)
    head = f"Revue publiée depuis Debussy (carte {card}) : {len(placed)} sur leurs lignes, {len(rest)} ci-dessous."
    return placed, "\n".join([head, *rest])


def review_message(branch: str, commit: str, spots: Sequence[tuple[Spot, str]]) -> str:
    """What a review tells the card's handler, in one message: each comment as `path:line` (`path:line-end` for a range) and its
    text, grouped by file in the diff's order (`spots` come in it); removed lines say so. A text may carry the paths of its files
    (`with_files`), under it. A comment on the file reads `path` (le fichier)."""
    lines = [f"Revue, branche {branch} ({commit}) :"]
    lines += [f"- `{_where(s)}`{_removed(s)}{' (le fichier)' if s.line == 0 else ''} : {text}" for s, text in spots]
    return "\n".join(lines)


def told(card: int, at: str, actor: Caller, text: str, files: int = 0, state: str = "") -> Entry:
    """The line of a message the Director told the card's handler (its kind: `told`): what he said, else how many files went with it."""
    return Entry(owner(card), at, actor, "told", text.strip() or f"{files} fichier(s) joint(s)", state=state)


def told_at(lines: Iterable[Entry]) -> str:
    """When the Director last told the card's handler something (`told`); empty: never."""
    return max((e.at for e in lines if e.kind == "told"), default="")


def told_back(lines: Iterable[Entry]) -> list[Entry]:
    """The answers told to whoever asked: the lines that keep the assignment of the question's author (`for`: `model.Route.key`). A
    demand's names the step it aims at."""
    return [e for e in lines if e.data.get("for") and e.kind != "demand"]


def taken_up(answer: Entry, journal: Iterable[Entry]) -> dict[str, Entry]:
    """The first line each session wrote on the card after `answer`, by session, in its whole `journal`."""
    first: dict[str, Entry] = {}
    for e in journal:
        if e.actor.kind == "session" and (e.id or 0) > (answer.id or 0):
            first.setdefault(e.actor.ref, e)
    return first


def talking(lines: Iterable[Entry], handler: Lent | None, below: Sequence[Lent] = ()) -> bool:
    """Whether the Director's last message to the card's handler is not yet taken in (`in_discussion`), read from the card's lines."""
    return in_discussion(told_at(lines), handler, below)


def in_discussion(last: str, handler: Lent | None, below: Sequence[Lent] = ()) -> bool:
    """Whether the Director's last message to the card's handler, told at `last`, is not yet taken in: it works (a run goes, or starts), a
    message waits for it or for one of its delegations, or, a card put aside having kept the message, no run ended since it was told
    (`told`: the time before the sending, so that a run that fails at once ends after it). No message, or no handler: no discussion."""
    if not last or handler is None:
        return False
    if any(s.status in ("starting", "running") or s.pending for s in (handler, *below)):
        return True
    return (handler.ended_at or "") < last


def facts(
    state: str,
    lines: Iterable[Entry],
    held: Mapping[int, Artifact],
    type: str = "",
    children: tuple[Child, ...] = (),
    talking: bool = False,
    blockers: tuple[Blocker, ...] = (),
) -> Facts:
    """What a board reads of a card: where it is, its type, the place of the last deposit of each type of artifact, the last decision
    of each (its option, its place), the last demand for each step, and its lines (each with its kind and the place of the line it
    answers), by the journal's order. The board folds the deposits, the decisions and the demands (`board.fold`); the card says which
    line answers which, and what suspends a verdict, from what its deposits hold (`held`, their rows by place)."""
    found = list(lines)
    deposits, decisions, demands, tested, moved, wishes = fold(found)
    placed = tuple(Line(e.id, e.kind, answered(e)) for e in found if e.id is not None)
    at, open_ = _interactive(found, held, deposits)
    feedback: dict[str, tuple[int, ...]] = {}
    for e in found:
        if (t := _feedback(e, deposits)) and e.id is not None:
            feedback[t] = (*feedback.get(t, ()), e.id)
    return Facts(
        state=state,
        type=type,
        deposits=deposits,
        decisions=decisions,
        demands=demands,
        wishes=wishes,
        lines=placed,
        interactive_at=at,
        feedback=feedback,
        talking=talking,
        unresolved=open_,
        children=children,
        blockers=blockers,
        tested=tested,
        moved=moved,
    )


def _feedback(e: Entry, deposits: Mapping[str, int]) -> str:
    """The type whose last deposit the line `e` asks something of, else empty: a comment of the Director on that deposit (a comment on a diff
    names a path, no artifact, and asks nothing here), but a bare `conform`, which only says it is right."""
    if e.kind != "comment" or not is_director(e.actor) or not e.data.get("artifact", "").isdigit():
        return ""
    if _mark(e.data) == "conform" and not e.data.get("comment", e.text).strip():
        return ""
    return next((t for t, n in deposits.items() if n == int(e.data["artifact"])), "")


def awaits(
    lines: Sequence[Entry], held: Mapping[int, Artifact], type: str, judge: Callable[[Facts], Sequence[str]]
) -> list[tuple[str, ...]]:
    """After each line, what `judge` says of the card's facts as of that line, re-judged only at a `state`, `artifact`, `decision` or `measured`
    line, or a comment that asks something of a last deposit (`_feedback`), the others keeping the last answer. The journal is replayed once,
    the facts kept up to date line by line, without its cost growing with the square of the journal. It is not `facts` on each prefix: the replay
    never judges on a `told` line nor on a question or its answer, and its facts never carry `talking` (the runs are not in the journal). So the
    frieze keeps a wait for the Director through a discussion and through a question that is open, which the Gate itself (`Facts.talking`, `waiting`) shuts."""
    found: list[tuple[str, ...]] = []
    now: tuple[str, ...] = ()
    state = ""
    deposits, decisions, demands, tested, moved, _ = fold(())
    placed: list[Line] = []
    seen: list[Entry] = []
    at = 0
    feedback: dict[str, tuple[int, ...]] = {}
    for e in lines:
        seen.append(e)
        state = e.text if e.kind == "state" else state
        if e.id is not None:
            if e.kind in ("artifact", "decision", "demand", "measured", "state"):  # the only kinds `fold` reads: no fold for the others
                d, c, m, t, mv, _ = fold((e,))
                tested = t or tested
                moved = mv or moved
                deposits.update(d)
                for kind in d:
                    feedback.pop(kind, None)
                decisions.update(c)
                demands.update(m)
            placed.append(Line(e.id, e.kind, answered(e)))
            if e.kind in ("reply", PROTOTYPE_ANSWER) or (
                e.kind == "artifact"
                and (a := held.get(e.id))
                and a.deposit.interactive
                and _asks(a, _chosen(seen, {n: x for n, x in held.items() if n <= e.id}).get(e.id, {}))
            ):
                at = max(at, e.id)
        asked = ""
        if e.id is not None and (asked := _feedback(e, deposits)):
            feedback[asked] = (*feedback.get(asked, ()), e.id)
        if asked or e.kind in ("state", "artifact", "decision", "measured"):
            open_: tuple[str, ...] = ()
            if any((a := held.get(n)) is not None and a.deposit.interactive for n in deposits.values()):
                open_ = _interactive(seen, held, deposits)[1]
            now = tuple(
                judge(
                    Facts(
                        state=state,
                        type=type,
                        deposits=dict(deposits),
                        decisions=dict(decisions),
                        demands=dict(demands),
                        lines=tuple(placed),
                        interactive_at=at,
                        feedback=dict(feedback),
                        unresolved=open_,
                        tested=tested,
                        moved=moved,
                    )
                )
            )
        found.append(now)
    return found


def _interactive(lines: Sequence[Entry], held: Mapping[int, Artifact], deposits: Mapping[str, int]) -> tuple[int, tuple[str, ...]]:
    """What suspends a verdict: the place of the last interactive deposit among `lines`, and the types whose last deposit is interactive
    and not answered yet. A questionnaire is answered when each question it asks has an answer; any other deposit, when a line that
    answers (an answer to a question, a `prototype-answer`) comes after it; a dag, when a box is not done (a dashed one included)."""
    placed = {e.id for e in lines if e.kind == "artifact"}
    flagged = {n: a for n, a in held.items() if a.deposit.interactive and n in placed}
    replies = [e.id for e in lines if e.id is not None and e.kind in ("reply", PROTOTYPE_ANSWER)]
    if not flagged:
        return max(replies, default=0), ()
    stand = _chosen(lines, {n: a for n, a in held.items() if n in placed})
    chosen = {n: stand.get(n, {}) for n in flagged}
    open_: list[str] = []
    for type, n in deposits.items():
        if (a := flagged.get(n)) is None:
            continue
        questions = a.deposit.questions
        if a.deposit.nodes:
            waits = boxes.undone(_states(lines, {p: x for p, x in held.items() if p in placed}, {}).get(n, {}))
        else:
            waits = _asks(a, chosen[n]) if questions else not any(r > n for r in replies)
        if waits:
            open_.append(type)
    # The answers invalidate the pieces deposited before them: a verdict is asked only on pieces deposited after the last answer. A
    # questionnaire deposited with nothing to ask (each question answered, as `_asks` says) invalidates nothing.
    asking = [n for n, a in flagged.items() if _asks(a, chosen[n])]
    return max([*asking, *replies], default=0), tuple(open_)


def _asks(a: Artifact, chosen: Mapping[str, str]) -> bool:
    """Whether an interactive deposit still asks something, given what stands on it (`chosen`): a questionnaire, while a question it asks
    has no answer; any other deposit (a prototype, a dag), always: its own rule says when it is answered."""
    if not a.deposit.questions or a.deposit.nodes:
        return True
    return any(q.id not in chosen for q in applicable(a.deposit.questions, chosen))


def artifacts(
    lines: Iterable[Entry], held: Mapping[int, Artifact], words: Words, names: Mapping[str, str] | None = None, working: bool = False
) -> list[ArtifactView]:
    """What a card holds (`held`, its rows by place), in the journal's order, each type as its board names it now, a questionnaire's
    questions each with its last answer and the comments made on each, read from its lines. `working`: its handler has a run."""
    notes = _notes(lines, held, names or {}, working, words)
    return [_artifact(a, words, names or {}, notes) for _, a in sorted(held.items())]


@dataclass(frozen=True)
class Notes:
    """What was said on deposits, by the place of each: the last answer to each of its questions (by question id) and the comments on
    it."""

    replies: Mapping[int, Mapping[str, AnswerView]]
    comments: Mapping[int, list[CommentView]]
    states: Mapping[int, Mapping[str, NodeState]] = field(default_factory=dict)
    follow: Mapping[int, Mapping[str, tuple[Sequence[CommentView], str, int]]] = field(default_factory=dict)
    made: Mapping[int, Mapping[str, str]] = field(default_factory=dict)
    before: Mapping[int, list[Earlier]] = field(default_factory=dict)


def _mark(data: Mapping[str, str]) -> Mark | None:
    """The mark a comment's line says: `mark`, else `conform` for a line written before marks (`validated`), else none."""
    given = data.get("mark")
    if given == "adjust":
        return "adjust"
    return "conform" if given == "conform" or data.get("validated") else None


def _zone(data: Mapping[str, str]) -> Zone | None:
    """The zone a comment's line says, none when it says none or says it badly: a line read never raises."""
    given = data.get("zone")
    if not given:
        return None
    try:
        return Zone.model_validate(given)
    except ValueError:
        return None


def _rank(data: Mapping[str, str]) -> int:
    """The rank of a comment's excerpt (card 524): `nth` as written, 1 when absent or unreadable (a line read never raises)."""
    try:
        return max(int(data.get("nth", 1)), 1)
    except TypeError, ValueError:
        return 1


def _notes(
    lines: Iterable[Entry], held: Mapping[int, Artifact], names: Mapping[str, str], working: bool = False, words: Words | None = None
) -> Notes:
    found = list(lines)
    comments: dict[int, list[CommentView]] = {}
    boxed: dict[tuple[str, str], list[CommentView]] = {}
    for e in found:
        if e.kind == "comment" and "artifact" in e.data:
            said = CommentView(
                text=e.data.get("comment", e.text),
                id=e.id or 0,
                mark=_mark(e.data),
                zone=_zone(e.data),
                line=int(e.data.get("line", 0)),
                end_line=int(e.data.get("end_line") or e.data.get("line") or 0),
                anchor=e.data.get("anchor", ""),
                excerpt=e.data.get("excerpt", ""),
                nth=_rank(e.data),
                at=e.at,
                actor=key(e.actor),
                actor_name=shown(e.actor, names),
            )
            place = int(e.data["artifact"])
            comments.setdefault(place, []).append(said)
            if e.data.get("box") and place in held:
                boxed.setdefault((held[place].deposit.type, e.data["box"]), []).append(said)
    sends = [(e.id, r.artifact, r.question) for e in found if e.kind == "reply" and e.id is not None and (r := replied(e))]
    made = {
        e.id: e.data
        for e in found
        if e.kind == "artifact" and e.id is not None and e.id in held and (e.data.get("recipe") or e.data.get("commit"))
    }
    closing = seals(found, words) if words else {}
    before = {a.place: earlier(a, held.values(), closing, comments) for a in held.values() if a.deposit.proposals}
    return Notes(
        _replies(found, held, names), comments, _states(found, held, names), boxes.follow(held, sends, boxed, working), made, before
    )


def recalled(a: Artifact | None, line: int, lines: Iterable[Entry], held: Mapping[int, Artifact], words: Words) -> tuple[int, Mark] | None:
    """The version and mark the proposal of `a` on `line` had in an earlier version, None when `line` carries none or it was never marked."""
    p = next((x for x in a.deposit.proposals if x.line == line), None) if a else None
    if a is None or p is None:
        return None
    c = carried(p.id, _notes(lines, held, {}, False, words).before.get(a.place, ()))
    return (c.version, c.mark) if c else None


def _artifact(a: Artifact, words: Words, names: Mapping[str, str], notes: Notes) -> ArtifactView:
    label = type_label(words.artifacts, a.deposit.type)
    return ArtifactView.of(
        a,
        label,
        names,
        notes.replies.get(a.place, {}),
        notes.comments.get(a.place, []),
        notes.states.get(a.place),
        notes.follow.get(a.place),
        notes.made.get(a.place),
        words.recipes.get(notes.made.get(a.place, {}).get("recipe", ""), ""),
        standing(a, notes.comments.get(a.place, []), notes.before.get(a.place, ())),
    )


def _replies(lines: Iterable[Entry], held: Mapping[int, Artifact], names: Mapping[str, str]) -> dict[int, dict[str, AnswerView]]:
    """The answer to each question (`_standing`), by the place of the deposit it stands on and its id, as a page shows it."""
    return _standing([(place, question, a.option, a) for place, question, a in _answers(lines, held, names)], held)


def _chosen(lines: Iterable[Entry], held: Mapping[int, Artifact]) -> dict[int, dict[str, str]]:
    """The option each answer that stands chose (`_standing`), empty for a free one: `_replies` for a rule, which reads nothing else of it."""
    return _standing([(r.artifact, r.question, r.option, r.option) for e in lines if e.kind == "reply" for r in (replied(e),)], held)


def _standing[A](given: Sequence[tuple[int, str, str, A]], held: Mapping[int, Artifact]) -> dict[int, dict[str, A]]:
    """Of the answers `given` (the place of the deposit each is to, its question, its option, what is kept of it), in the journal's order,
    those that stand, by place and question. A dag's place has its own answers, the last to each question. A questionnaire's has those
    that stand on it (`answers_kept`, card 546): the last answer to a question, given on it or on an earlier deposit of its type, while
    the question keeps its print; none given on a later deposit."""
    out: dict[int, dict[str, A]] = {}
    if not given:
        return out
    for place, question, _, answer in given:
        if place in held and held[place].deposit.nodes:
            out.setdefault(place, {})[question] = answer
    asked: dict[str, list[int]] = {}
    for n, a in sorted(held.items()):
        if a.deposit.questions and not a.deposit.nodes:
            asked.setdefault(a.deposit.type, []).append(n)
    for places in asked.values():
        for i, place in enumerate(places):
            seen = places[: i + 1]
            last = {q: (p, option, a) for p, q, option, a in given if p in seen}
            on = {place, *(p for p, _, _ in last.values())}  # the prints of the other deposits decide of no answer: they are not worked out
            kept = answers_kept([(p, held[p].deposit.questions) for p in seen if p in on], last)
            if kept:
                out[place] = kept
    return out


def _answers(lines: Iterable[Entry], held: Mapping[int, Artifact], names: Mapping[str, str]) -> list[tuple[int, str, AnswerView]]:
    """Each answer, in the journal's order: the place of the deposit it is to, its question, and what it says."""
    out: list[tuple[int, str, AnswerView]] = []
    for e in lines:
        if e.kind == "reply":
            r = replied(e)
            asked = held[r.artifact].deposit.every_question if r.artifact in held else ()
            q = next((x for x in asked if x.id == r.question), None)
            label = (q.option(r.option) if q else None) or r.option
            out.append(
                (
                    r.artifact,
                    r.question,
                    AnswerView(option=r.option, label=label, note=r.note, at=e.at, actor=key(e.actor), actor_name=shown(e.actor, names)),
                )
            )
    return out


def _states(lines: Iterable[Entry], held: Mapping[int, Artifact], names: Mapping[str, str]) -> dict[int, Mapping[str, NodeState]]:
    """The boxes of the last dag of each type, each in its state (`dag_states`), by the place of that dag. The answers to a type's
    questions count from whichever version they were given on: the last one to each question stands."""
    seen = boxes.places(held)
    if not seen:
        return {}
    given = _answers(lines, held, names)
    return {places[-1]: boxes.states(held, places, given) for places in seen.values()}


def box_states(lines: Iterable[Entry], held: Mapping[int, Artifact], type: str) -> dict[str, NodeState]:
    """The boxes of the last dag of `type`, each in its state (empty: none deposited)."""
    return dict(next((s for p, s in _states(lines, held, {}).items() if held[p].deposit.type == type), {}))


def box_given(lines: Iterable[Entry], held: Mapping[int, Artifact]) -> list[tuple[int, str, AnswerView]]:
    """Each answer given to a question, in the journal's order, as the rule of the boxes reads them (`card.boxes`)."""
    return _answers(lines, held, {})


def taken(e: Entry, names: Mapping[str, str] | None = None) -> DecisionTaken:
    """A decision's line, as it was taken."""
    c = chosen(e)
    return DecisionTaken(
        id=e.id or 0,
        decision=c.decision,
        option=c.option,
        text=e.text,
        green=c.green,
        note=c.note,
        at=e.at,
        actor=key(e.actor),
        actor_name=shown(e.actor, names or {}),
    )


def decisions(lines: Iterable[Entry], names: Mapping[str, str] | None = None) -> list[DecisionTaken]:
    """The decisions taken on a card, in the journal's order."""
    return [taken(e, names) for e in lines if e.kind == "decision"]


def groups(
    lines: Iterable[Entry],
    held: Mapping[int, Artifact],
    words: Words,
    names: Mapping[str, str],
    awaited: Iterable[DecisionView] = (),
    working: bool = False,
) -> list[ArtifactGroup]:
    """A card's artifacts by category and type, as its board declares them now (`artifact.shelves`, the rule), each type with its
    versions, whether a decision awaited is taken on it, and how many questions of its current version are asked, answered and open (a
    dag's open are its boxes ready or reopened). `working`: the card's handler has a run."""
    found = list(lines)
    notes = _notes(found, held, names, working, words)
    asked = {t for x in awaited for t in x.on}
    declared = {t.id: t for t in words.types}
    placed = {e.id: e for e in found if e.id is not None}
    out: list[ArtifactGroup] = []
    named = {t for e in found if e.kind == "demand" for t in (*e.data.get("required", "").split(), *e.data.get("optional", "").split())}
    for g, shelved in shelves(held.values(), seals(found, words), words.types, named).items():
        types: list[ArtifactsOfType] = []
        for t, held_versions in shelved:
            a = declared.get(t)
            versions = _versions(held_versions, placed, words, names, notes, declared_type(a).reference if a else "")
            current = versions[-1] if versions and versions[-1].decision is None else None
            posed = [q for d in current.deposits for q in d.questions if q.asked] if current else []
            types.append(
                ArtifactsOfType(
                    type=t,
                    label=a.label if a else type_label({}, t),
                    form=a.form if a else undeclared_form(x for v in held_versions for x in v.artifacts),
                    description=a.description if a else "",
                    cite=a.cite if a else True,
                    count=sum(len(v.deposits) for v in versions),
                    awaited=t in asked,
                    open=sum(1 for q in posed if q.answer is None)
                    + sum(n.state in boxes.BOX_STATES for d in current.deposits for n in d.nodes)
                    if current
                    else 0,
                    questions=len(posed),
                    answered=sum(1 for q in posed if q.answer is not None),
                    versions=versions,
                )
            )
        out.append(ArtifactGroup(label=g, types=types))
    return out


def seals(lines: Iterable[Entry], words: Words) -> dict[int, tuple[str, ...]]:
    """The places that close a version, with the types each closes: a card's decisions, on what its board says each is taken on."""
    return {e.id: words.decisions.get(chosen(e).decision, ()) for e in lines if e.kind == "decision" and e.id is not None}


def declared_type(a: ArtifactTypeView) -> ArtifactType:
    """A type of artifact as its board declares it, in the module Artefact's words."""
    axes = tuple((n, tuple(v)) for n, v in a.axes.items())
    return ArtifactType(
        a.id,
        a.label,
        a.group,
        a.form,
        a.optional,
        a.interactive,
        a.description,
        axes,
        tuple(a.default.items()),
        a.skill,
        run=tuple(a.run),
        cwd=a.cwd,
        repository=a.repository,
        contract=a.contract,
        plan=a.plan,
        findings=a.findings,
        walkthrough=a.walkthrough,
        handoff=a.handoff,
        cite=a.cite,
    )


def _versions(
    found: Sequence[Version], lines: Mapping[int, Entry], words: Words, names: Mapping[str, str], notes: Notes, reference: str = ""
) -> list[VersionView]:
    """The views of a type's versions (`artifact.versions`, the rule), each with the decision that closed it and what its captures
    prove (`artifact.proofs`)."""
    out: list[VersionView] = []
    for n, v in enumerate(found, 1):
        first = v.artifacts[0].deposit
        deposits = [_artifact(a, words, names, notes) for a in v.artifacts]
        proven = proofs(v, deposits, reference)
        out.append(
            VersionView(
                n=n,
                deposits=deposits,
                commit=first.commit,
                commit_at=first.commit_at,
                decision=taken(lines[v.closed], names) if v.closed else None,
                proofs=proven,
                conform=sum(p.mark == "conform" for p in proven),
                adjust=sum(p.mark == "adjust" for p in proven),
            )
        )
    return out


def since(lines: Iterable[Entry]) -> str:
    """When the card entered the state it is at: its last `state` line (empty: it has none)."""
    return next((e.at for e in reversed(list(lines)) if e.kind == "state"), "")


def course(
    lines: Iterable[Entry],
    words: Words,
    shape: Sequence[StageShape],
    state: str,
    now: str,
    awaited: Iterable[str] = (),
    held: Iterable[str] = (),
) -> list[CourseStage]:
    """The card's course: the shape its type gives (`cycle.course`, cut by its decisions) filled with what the card lived. Each stage has
    its states as steps, the card's visits (from its `state` lines), the time it spent there (to `now` for the current one), and whether
    it is there, was there, or never went. A decision is awaited (`awaited`: the ids the card awaits), held (`held`: asked, not receivable yet), taken (its last line says with
    which option) or to come. A free piece moves to the stage of the state the card was at when it first deposited it. The states the
    card went to that no stage holds come in a last stage."""
    found = list(lines)
    moves = [e for e in found if e.kind == "state"]
    visits: dict[str, list[Visit]] = {}
    for i, e in enumerate(moves):
        visits.setdefault(e.text, []).append(Visit(entered=e.at, left=moves[i + 1].at if i + 1 < len(moves) else None))

    def step(s: str) -> CourseStep:
        v = visits.get(s, [])
        status: Literal["current", "visited", "never"] = "current" if s == state else "visited" if v else "never"
        return CourseStep(
            state=s, label=words.states.get(s, s), status=status, visits=v, seconds=sum(_seconds(x.entered, x.left or now) for x in v)
        )

    def stage(id: str, label: str, states: Iterable[str]) -> CourseStage:
        steps = [step(s) for s in states]
        status: Literal["current", "visited", "never"] = (
            "current" if any(s.status == "current" for s in steps) else "visited" if any(s.visits for s in steps) else "never"
        )
        return CourseStage(stage=id, label=label, status=status, seconds=sum(s.seconds for s in steps), steps=steps)

    taken = {c.decision: (c, e) for e in found if e.kind == "decision" for c in [chosen(e)]}
    stage_at = {s: g.id for g in shape for s in g.states}

    def decided(x: DecisionShape) -> CourseDecision:
        label = x.decision.label
        base = {"decision": x.decision.id, "label": label, "before": x.before, "opens": stage_at[x.before], "pieces": x.pieces}
        if x.decision.id in set(awaited):
            return CourseDecision(status="awaited", **base)  # type: ignore[arg-type]
        if x.decision.id in set(held):
            return CourseDecision(status="held", **base)  # type: ignore[arg-type]
        if (t := taken.get(x.decision.id)) is None:
            return CourseDecision(status="upcoming", **base)  # type: ignore[arg-type]
        c = t[0]
        option = next((o.label for o in x.decision.options if o.id == c.option), c.option)
        return CourseDecision(status="taken", option=c.option, option_label=option, green=c.green, **base)  # type: ignore[arg-type]

    first: dict[str, str] = {}
    for e in found:
        if e.kind == "artifact":
            first.setdefault(e.data.get("type", ""), e.state)
    where = {t: stage_at[s] for t, s in first.items() if s in stage_at}
    rank = {t.id: i for i, t in enumerate(words.types)}
    out: list[CourseStage] = []
    for g in shape:
        built = stage(g.id, g.label, g.states)
        built.result = g.result
        built.decisions = [decided(x) for x in g.decisions]
        mine = [p for h in shape for p in h.pieces if p.role == "free" and where.get(p.type, shape[0].id) == g.id]
        built.pieces = sorted([p for p in g.pieces if p.role != "free"] + mine, key=lambda p: rank.get(p.type, len(rank)))
        out.append(built)
    if strays := [s for s in visits if s not in stage_at]:
        out.append(stage(*OFF_BOARD, strays))
    return out


def awaiting(
    found: Iterable[DecisionView], lines: Iterable[Entry], held: Mapping[int, Artifact], words: Words, names: Mapping[str, str], now: str
) -> list[AwaitedView]:
    """The decisions a card awaits (its board says which), each with the deposits it is taken on (the current version of each type of
    its `on`), since when (the last of them) and for how long now."""
    if not (found := list(found)):
        return []
    all_lines = list(lines)
    current = {s.type: s for g in groups(all_lines, held, words, names) for s in g.types}
    entered = max((e.at for e in all_lines if e.kind == "state"), default="")  # a verdict asked again is awaited since the card's entry
    out: list[AwaitedView] = []
    for x in found:
        deposits = [d for t in x.on if (s := current.get(t)) and s.versions for d in s.versions[-1].deposits]
        at = max(entered, *(d.at for d in deposits)) if deposits or entered else ""
        out.append(AwaitedView(**x.model_dump(), since=at, waiting=_seconds(at, now) if at else 0, deposits=deposits))
    return out


def waiting(
    found: Iterable[WaitingView], lines: Iterable[Entry], names: Mapping[str, str], personas: Mapping[str, AgentPersona | None]
) -> list[WaitingLine]:
    """The lines of the card's journal that wait for an answer (its board says which), each with what it says, when and by whom, and
    the agent that plays its session and whether it has a face (`personas`, by session's id: a session of none has no entry); one the
    journal does not hold is left out (as `awaiting_since` leaves it out)."""
    if not (found := list(found)):
        return []
    said = {e.id: e for e in lines if e.id is not None}
    out: list[WaitingLine] = []
    for w in found:
        if (e := said.get(w.id)) is None:
            continue
        p = personas.get(e.actor.ref) if e.actor.kind == "session" else None
        out.append(
            WaitingLine(
                **w.model_dump(),
                text=e.text,
                at=e.at,
                actor=key(e.actor),
                actor_name=shown(e.actor, names),
                agent=p.id if p else "",
                has_face=p.has_face if p else False,
            )
        )
    return out


def options_chosen(lines: Iterable[Entry], held: Mapping[int, Artifact], artifact: int) -> dict[str, str]:
    """The answer to each question of a questionnaire (its line in the journal) that stands on it: the option chosen, empty for a free
    answer (`_standing`: the last one, kept from an earlier deposit while the question did not change)."""
    return _chosen(lines, held).get(artifact, {})


def unanswered(lines: Iterable[Entry], held: Mapping[int, Artifact], deposits: Iterable[int]) -> list[int]:
    """The places of the questionnaires, among the current deposits of a card (`Facts.deposits` values; what each holds in `held`), that
    still have a question with no answer: what makes the Director awaited (ADR 0025, D3), until each question that is asked has one (D2
    bis: one whose condition is not met is not asked); a dag, while a box is ready or reopened. In the journal's order."""
    asking = sorted(n for n in set(deposits) if n in held and (held[n].deposit.nodes or held[n].deposit.questions))
    if not asking:
        return []
    found = list(lines)
    chosen = _chosen(found, held)
    dags = _states(found, held, {})
    return [
        n
        for n in asking
        if (
            boxes.posed(dags.get(n, {}))
            if held[n].deposit.nodes
            else any(q.id not in chosen.get(n, {}) for q in applicable(held[n].deposit.questions, chosen.get(n, {})))
        )
    ]


def waited(lines: Iterable[Entry], words: Words) -> int:
    """How long, in seconds, the Director took over the decisions they took: from the last deposit each is taken on to the decision."""
    last: dict[str, str] = {}
    total = 0
    for e in lines:
        if e.kind == "artifact":
            last[e.data["type"]] = e.at
        elif e.kind == "decision" and is_director(e.actor):
            ats = [last[t] for t in words.decisions.get(chosen(e).decision, ()) if t in last]
            total += _seconds(max(ats), e.at) if ats else 0
    return total


def read(
    lines: Iterable[Entry], cards: Mapping[int, CardEntry], names: Mapping[str, str], words: Mapping[tuple[str, str], Words]
) -> list[JournalLine]:
    """The lines as a person reads them, in the order given: each with its card (from `cards`, by number), the state the card was at,
    as its board names it (`words`, by board and card type), who wrote it (a session by its name, from `names`), and its data; a line
    of a kind its card's type declares, with that kind's label."""
    out: list[JournalLine] = []
    for e in lines:
        c = cards[number(e)]
        w = words.get((c.board, c.type), Words())
        line = JournalLine(
            id=e.id or 0,
            at=e.at,
            actor=key(e.actor),
            actor_name=shown(e.actor, names),
            kind=e.kind,
            text=e.text,
            card=c.id,
            card_title=c.title,
            board=c.board,
            state=e.state,
            state_label=w.states.get(e.state, e.state),
            to=answered(e),
        )
        if e.kind == "artifact":
            t = e.data["type"]
            line = line.model_copy(update={"artifact": t, "label": type_label(w.artifacts, t)})
        elif e.kind == "decision":
            x = chosen(e)
            line = line.model_copy(update={"decision": x.decision, "option": x.option, "green": x.green, "note": x.note})
        elif e.kind == "reply":
            r = replied(e)
            line = line.model_copy(update={"option": r.option, "note": r.note})
        elif e.kind == "state" and "chosen" in e.data:
            line = line.model_copy(update={"note": CHOSEN_AT_ARMING})
        elif e.kind in w.kinds:
            line = line.model_copy(update={"label": w.kinds[e.kind]})
        out.append(line)
    return out


def lines(
    entries: Iterable[Entry],
    cards: Mapping[int, CardEntry],
    names: Mapping[str, str],
    words: Mapping[tuple[str, str], Words],
    held: Mapping[int, Artifact],
    players: Mapping[str, AgentPersona],
) -> list[Read]:
    """The lines as the module Journal reads them, in the order given (ADR 0070): `read`'s, in the module's form. Each has its card as its
    owner (its title), its board as the owner it falls under, its role, weight and tone, and, as its board names its states now, the rank
    of its state in the course and the end that state leads to. A deposit's `file` is read from its row (`held`, by place), and
    a session's line says the agent that plays it (`players`, by session's id)."""
    out: list[Read] = []
    none = Words()  # one for every card whose board and type declare nothing, not one a line
    ranks: dict[tuple[str, str], dict[str, int]] = {}  # each (board, type)'s states by rank, once, not a list searched a line
    for e in entries:
        c = cards[number(e)]
        w = words.get(k := (c.board, c.type), none)
        if (r := ranks.get(k)) is None:
            r = ranks[k] = {s: i for i, s in enumerate(w.states)}
        p = players.get(e.actor.ref) if e.actor.kind == "session" else None
        out.append(_line(e, c, w, r, names, held.get(e.id or 0), p))
    return out


def _line(
    e: Entry, c: CardEntry, w: Words, ranks: Mapping[str, int], names: Mapping[str, str], row: Artifact | None, p: AgentPersona | None
) -> Read:
    more: dict[str, Any] = {"files": []}  # given: a list by default is copied deep for each line
    if e.kind == "created":
        more["files"] = brief_files(c)
    elif "attached" in e.data:
        more["files"] = file_refs(e.data["attached"])
    if e.kind == "artifact":
        t = e.data["type"]
        label = type_label(w.artifacts, t)
        declared = next((a.form for a in w.types if a.id == t), None)
        more |= {"label": label, "file": _file(e, label, row, declared)}
    elif e.kind == "decision":
        x = chosen(e)
        tone: Tone = "green" if x.green else "not_green"
        more |= {"note": x.note, "tone": tone}
    elif e.kind == "reply":
        more["note"] = replied(e).note
    elif e.kind == "state" and "chosen" in e.data:
        more["note"] = CHOSEN_AT_ARMING
    elif e.kind in w.kinds:
        more["label"] = w.kinds[e.kind]
    return Read(
        id=e.id or 0,
        at=e.at,
        actor=key(e.actor),
        actor_name=shown(e.actor, names),
        owner=e.owner,
        owner_name=c.title,
        parent=f"board:{c.board}" if c.board else "",
        parent_name=w.board,
        kind=e.kind,
        text=e.text,
        to=answered(e),
        weight=_weight(e.kind),
        role=_role(e.kind, w),
        state=e.state,
        state_label=w.states.get(e.state, e.state),
        state_rank=ranks.get(e.state, -1),
        state_ranks=len(ranks),
        state_end=cast(End, w.ends.get(e.state, "")),
        player=p.id if p else "",
        player_name=p.name if p else "",
        has_face=p.has_face if p else False,
        **more,
    )


def _weight(kind: str) -> Weight:
    return "trace" if kind in TRACES else "fact"


def _role(kind: str, w: Words) -> Role:
    """The role of a line's kind: the core's own, else a kind its type declares: one that answers, one that is answered (it asks), any
    other (it says)."""
    if kind in ROLES:
        return ROLES[kind]
    if kind in w.answers:
        return "answers"
    return "asks" if kind in w.answers.values() else "says"


def _file(e: Entry, label: str, row: Artifact | None, declared: str | None) -> FileRef:
    """The file a deposit is, from its row (a link, or a row not found, is never an image), in the form its type declares (`declared`):
    a free deposit's is read on its address, a type its board no longer declares is a file."""
    if row is None:
        return FileRef(name=e.text, label=label, form=declared or "file")
    image = not video_named(row.name) and (
        bool(row.deposit.shot) or (not row.deposit.url and pictured(row.name))
    )  # a capture is an image unless it is a clip
    url = row.deposit.url
    form = declared or (undeclared(bool(url and not row.deposit.file)) if is_free(e.data["type"]) else "file")
    return FileRef(name=row.name, label=label, image=image, url=url, form=form)


def _seconds(start: str, end: str) -> int:
    """The seconds between two stamps of the ledger (`2026-11-09T10:17:00Z`); none when one cannot be read."""
    try:
        return max(0, int(clock.seconds(start, end)))
    except ValueError:
        return 0


@dataclass(frozen=True, kw_only=True)
class Judged:
    """What a card's journal and its deposits say of it, as its board judges them (`judged`): all that its activity and its tile take of
    them, and nothing that moves without them (its sessions, its place in line, the time that passes).

    facts, awaited, held     what its board reads of it, the decisions it awaits, those asked and not receivable
    asked, asking, opened    the lines that wait for the Director's answer, as its board says them and as they were written; the places of
                             the questionnaires with a question open
    handled, deposited       whether its type gives it a handler; what it carries, and what was demanded of it, by type
    at, told, said, spoke    the stamps of the lines its activity is dated by, by their place; when the Director last told its handler
                             something; its last progress; when it last said where it is (ADR 0046), on a board that watches its cards
    answers, provisional     the answers told to whoever asked, each with who took it up (`taken_up`), of a card in progress; whether its
                             title is still the one derived from its brief
    measure, ended, stay     its last measure, read against the ranges of its board; when it entered the end it rests in, delivered;
                             where its stay stands, once above its target (`overstays`)"""

    facts: Facts
    awaited: Sequence[DecisionView] = ()
    held: Sequence[HeldView] = ()
    asked: Sequence[WaitingView] = ()
    asking: Sequence[Entry] = ()
    opened: Sequence[int] = ()
    handled: bool = False
    deposited: Sequence[DepositCount] = ()
    at: Mapping[int, str] = field(default_factory=dict)
    told: str = ""
    said: Entry | None = None
    spoke: str = ""
    answers: Sequence[tuple[Entry, Mapping[str, Entry]]] = ()
    provisional: bool = False
    measure: CardMeasure | None = None
    ended: str = ""
    stay: tl.Stay | None = None


def judged(
    c: CardEntry,
    facts: Facts,
    lines: Sequence[Entry],
    held: Mapping[int, Artifact],
    cycles: Cycles | None = None,
    *,
    said: Entry | None = None,
    spoke: str = "",
    titled: Entry | None = None,
    measured: Entry | None = None,
    answers: Sequence[tuple[Entry, Mapping[str, Entry]]] = (),
    stay: tl.Stay | None = None,
) -> Judged:
    """`c` judged by its board's `cycles` (None: it is on none) on its `facts`, the `lines` they were read from and what its deposits hold
    (`held`). An archived card awaits nothing and was demanded nothing. `said`, `titled`, `measured`: its last line of progress, of a title
    and of a measure; `spoke`, `answers`, `stay`: read by the caller."""
    rules = cycles.cards if cycles is not None else None
    live = rules if c.archived_at is None else None
    type = rules.type_of(facts) if rules else None
    asked = [w for w in live.waiting(facts) if w.answerable] if live else []
    opened = unanswered(lines, held, facts.deposits.values()) if live else []
    links = {n for n, a in held.items() if a.deposit.url}
    counts = Counter(e.data["type"] for e in lines if e.kind == "artifact" and e.id not in links)
    counts.update(t for t, _ in {(a.deposit.type, address(a.deposit.url)) for a in held.values() if a.deposit.url})
    pending = live.pending(facts) if live else {}
    dated = {*facts.deposits.values(), *(x.id for x in facts.lines if x.to), *(w.id for w in asked), *opened}
    delivered = live is not None and live.outcome(facts.state) == "success"
    return Judged(
        facts=facts,
        awaited=live.awaited(facts) if live else [],
        held=live.held(facts) if live else [],
        asked=asked,
        asking=[e for e in lines if e.id in {w.id for w in asked}] if asked else [],
        opened=opened,
        handled=type is not None and type.handler is not None,
        deposited=[
            DepositCount(id=a.id, label=a.label, count=counts[a.id], asked=pending.get(a.id, ""))
            for a in (type.artifacts if type else [])
            if counts[a.id] or a.id in pending
        ],
        at={e.id: e.at for e in lines if e.id in dated},
        told=told_at(lines),
        said=said,
        spoke=spoke,
        answers=answers,
        provisional=provisional(titled),
        measure=card_measure(measured, rules.targets) if rules and measured else None,
        ended=tl.ended_at(lines, live.outcome) if live and delivered else "",
        stay=stay,
    )


def overstays(c: CardEntry, cycles: Cycles | None, now: str) -> bool:
    """Whether the card has been in its state for longer than its board aims at (ADR 0078), the wait for the Director and its pauses
    counted: its net time is then what is set against the target."""
    if cycles is None or c.archived_at is not None or (limit := dict(cycles.cards.targets.stay).get(c.state)) is None:
        return False
    return not cycles.cards.outcome(c.state) and _stayed(c, now) > limit


def _stayed(c: CardEntry, now: str) -> int:
    return round(clock.seconds(c.state_at or c.created_at, now))


def figures(c: CardEntry, read: Judged, cycles: Cycles | None, cost: float, now: str) -> tuple[Gap, ...]:
    """The targets of `c`'s board that apply to it, read at `now` (ADR 0078): the one definition of its three figures. Its cost is
    `cost`; its lead runs from its birth to now while it is under way, to its entry into the end it rests in when it has succeeded, and
    none when it failed; its stay, under way alone, is the time in its state, and, once that is above the target, its net time
    (`timeline.Stay.net`): waiting for a place counts. None when no target applies, or off the board (archived)."""
    if cycles is None or c.archived_at is not None or not (targets := cycles.cards.targets):
        return ()
    outcome = cycles.cards.outcome(c.state)
    lead = None if outcome == "failure" else round(clock.seconds(c.created_at, (read.ended or c.state_at) if outcome else now))
    stay = None if outcome else read.stay.net(now) if read.stay and overstays(c, cycles, now) else _stayed(c, now)
    return targets.gaps(c.type, c.state, cost=cost, lead_s=lead, stay_s=stay)


def out(c: CardEntry, read: Judged, cycles: Cycles | None, cost: float, now: str) -> list[ms.Tracked]:
    """The figures of `c` out of their range, by name: what its page counts (`signal`), for its tile and a listing."""
    return outside(read.measure, figures(c, read, cycles, cost, now))


@dataclass(frozen=True, kw_only=True)
class ActivityFacts:
    """What `Activity` gathers for one card, a record and no interface: `judged` what its journal and its deposits say of it. `owned`,
    `handler`, `below`: its sessions, the one that handles it, the sessions of the delegations under its assignments (in no session's tree:
    they count as work); `agent`, `agent_names`: the handler's agent and what a person reads of each agent at work; `jobs` its live jobs;
    `cost` its one figure; `missed` the figures judged over their target. `turn` its rank in the line, `queued_paused` whether its state's
    pause holds it, `aside` since when and why the Director put it aside (ADR 0059). `kept`, `told`: the task steward that keeps it and the
    key of what it was last told for the watch; `stage` the stage steward that has it in hand."""

    judged: Judged
    owned: Sequence[Lent] = ()
    handler: Lent | None = None
    below: Sequence[Lent] = ()
    agent: str = ""
    agent_names: Mapping[str, str] = field(default_factory=dict)
    jobs: Sequence[Job] = ()
    cost: float = 0.0
    missed: Sequence[str] = ()
    turn: int = 0
    queued_paused: bool = False
    aside: tuple[str, str] | None = None
    kept: str = ""
    told: tuple[str, ...] | None = None
    stage: str = ""


def _waits(read: ActivityFacts) -> list[CycleWait]:
    """What a card waits for besides its handler's word: the delegations under it (reports, messages in line), its live jobs, and the
    message its handler waits a place for."""
    below, handler = read.below, read.handler

    def on(s: Lent, verb: Literal["report", "place"]) -> WaitedOn:
        if verb == "place" and s.held_why:
            return WaitedOn(verb="barrier", label=s.held_why)
        said = s.title if verb == "report" else s.name
        return WaitedOn(verb=verb, label=said, session=s.id, agent=s.role, agent_name=read.agent_names.get(s.role, s.role))

    waits = [
        CycleWait("delegation", on(s, "report"), s.started_at, going=True)
        if s.status in ("starting", "running") or s.tree_active
        else CycleWait("queue", on(s, "place"), s.held_at or s.pending_since or s.started_at)
        for s in below
        if s.status in ("starting", "running") or s.tree_active or s.pending or s.status == "held"
    ]
    waits += [
        CycleWait("job", WaitedOn(verb="job", n=x.id, label=clipped(x.command)), job_since(x), going=True)
        if running(x)
        else CycleWait("job", WaitedOn(verb="job", n=x.id, label=clipped(x.command), place=x.place), job_since(x))
        for x in read.jobs
    ]
    if handler is not None and handler.pending and handler.status not in ("starting", "running"):
        waits.append(CycleWait("queue", on(handler, "place"), handler.held_at or handler.pending_since))
    return waits


def activity(c: CardEntry, read: ActivityFacts, cycles: Cycles | None, now: str) -> CardActivity:
    """What the card is doing now (ADR 0023): what is its own (its type's handler, its sessions and their trees, its journal's stamps, its
    progress) given to its board's `cycles`, which weigh it (`cycles.cards.doing`: its end states, what it awaits from the Director, how the
    board weighs its activity); None: on no board. `read.kept`, `read.told`: `kept_by` says who keeps the stop under way, once told."""
    handler, seen = read.handler, read.judged
    played = [*read.owned, *read.below]
    active = sum(s.status in ("starting", "running") for s in played) + sum(s.tree_active for s in played)
    sub_waiting = sum(s.tree_pending for s in played) + sum(s.pending > 0 for s in read.below)
    waiting = handler is not None and handler.status not in ("starting", "running") and handler.pending > 0
    works = Works(
        handled=seen.handled,
        handler_status="held" if waiting else handler.status if handler is not None else "",
        started_at=handler.started_at if handler is not None else "",
        ended_at=(handler.ended_at or "") if handler is not None else "",
        active=active,
        sub_waiting=sub_waiting,
        turn=read.turn,
        paused=read.aside[0] if read.aside else "",
        waits=tuple(_waits(read)),
        handed=bool(read.stage),
    )
    doing = (cycles if cycles is not None else Cycles.none()).cards.doing(
        seen.facts,
        seen.awaited,
        seen.asked,
        works,
        at=seen.at,
        entered=c.state_at or c.created_at,
        now=now,
        spoke=seen.spoke,
        opened=seen.opened,
        session=handler.name if handler is not None else f"card-{c.id}",
        told=seen.told,
    )
    kept = read.kept if doing.stalled and stop_told(read.told, doing.since) else ""
    return CardActivity(
        word=doing.word,
        since=doing.since,
        late=doing.late,
        late_by=doing.late_by,
        stalled=doing.stalled,
        kept_by=read.stage if doing.word == "handed" else kept,
        waits_for=doing.waits_for,
        waits_on=list(doing.waits_on),
        waits_at=doing.waits_at,
        handler=handler.id if handler is not None else "",
        handler_name=handler.label if handler is not None else "",
        handler_agent=read.agent if handler is not None else "",
        active=active,
        at_work=[AgentAtWork(agent=a, agent_name=read.agent_names.get(a, a), session=i) for a, i in agents_at_work(played, read.agent)],
        participants=[AgentAtWork(agent=a, agent_name=read.agent_names.get(a, a), session=i) for a, i in participants(played, read.agent)],
        cost_usd=round(read.cost, 6),
        deposited=list(seen.deposited),
        progress=seen.said.text if seen.said is not None else "",
        progress_at=seen.said.at if seen.said is not None else "",
        turn=read.turn,
        paused=read.queued_paused,
        paused_since=read.aside[0] if read.aside else "",
        paused_reason=read.aside[1] if read.aside else "",
        failure=handler.failure if handler is not None and doing.word == "failed" else "",
        quota_cut_at=handler.cut_at if handler is not None else "",
        missed=list(read.missed),  # type: ignore[arg-type]
        jobs=[
            CardJob(
                id=x.id,
                command=clipped(x.command),
                running=running(x),
                place=x.place,
                requested_at=x.requested,
                started_at=x.started,
                long_at=clock.shifted(x.requested, tl.LONG_WAIT_S),
            )
            for x in in_order(read.jobs)
        ],
    )
