"""journal: a card's journal, read in one place. It touches no file, no process, no ledger: it is handed the lines the ledger holds (and
what their boards call their words, and the parties' names) and returns what the card shows of them, the brick's views. A line's data
is written and read here, and nowhere else, but for the keys the board folds (`board.fold`: an artifact's `type`, a decision's
`decision` and `option`, a demand's `for`, `required` and `optional`): they are written here and read there.

The **journal** is the ordered, append-only list of what happened to a card, each line typed and signed by who declared it: the only
truth about the card. Each line keeps the state the card was at once it was written (the one a `state` line enters), so a journal is
read at any scope: a card's, a board's (the lines of its cards), a state's (the lines written while a card was at one state of a board),
the instance's (every card's line). Lines always come in the journal's order.

    deposit(…) / decision(…) / demand(…) / answer(…) / written(…)   the line of an artifact deposited, of a decision taken, of a demand
                                                   for a step, of a question answered, of a kind its type declares (naming the line
                                                   it answers: `to`)
    commented(…) / reviews(lines, files, names) / review_message(…)   the line of a comment (on a capture, or on a line of the diff),
                                                   the comments made on the lines of each file of the diff, what a review tells
    deposited(line) / chosen(line) / replied(line) / answered(line)   what such a line holds, typed
    facts(state, lines)                            what a board reads of a card: its last deposit of each type, its last decision of each,
                                                   and its lines, each with its kind and the place of the line it answers
    artifacts(lines, words, names) / decisions(lines, names)   the deposits and the decisions, as the card shows them; taken(line, names)
    groups(lines, words, names, awaited)           its artifacts by category and type, each type with its versions
    course(lines, words, state, now) / since(lines)    its course on its board's states, and when it entered the one it is at
    awaiting(found, lines, words, names, now) / waited(lines, words)   what it awaits since when; how long the Director took
    waiting(found, lines, names)                   the lines that wait for an answer, each with what it says (ADR 0024, D13)
    unanswered(lines, deposits)                    the current questionnaires that still have a question with no answer (ADR 0025, D3)
    read(lines, cards, names, words)               the lines as a person reads them: each with its card, its state, who wrote it,
                                                   a declared kind's label
    WEIGHED                                        the core's kinds of line a board reads on its page (it adds, to know what
                                                   waits, the kinds of an answer: `Rules.cards.weighed`)

A **version** of a type of artifact is its deposits since the last decision taken on that type (a decision whose `on` holds it): the
decision closes it, the next deposit opens the next one. An answer is to a question of a questionnaire's deposit; the last one counts."""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import Any, Literal

from debussy.artifact import Artifact, Deposit, Plan, Proof, Question, Shot, Version, applicable
from debussy.artifact import versions as artifact_versions
from debussy.board import ArtifactTypeView, ColumnView, DecisionView, Facts, Line, WaitingView, fold
from debussy.card import patch
from debussy.card.model import CardEntry, Choice, Entry, EntryKind, Reply
from debussy.card.patch import FilePatch
from debussy.card.views import (
    AnswerView,
    ArtifactGroup,
    ArtifactsOfType,
    ArtifactView,
    AwaitedView,
    CommentView,
    CourseStage,
    CourseStep,
    DecisionTaken,
    DiffComment,
    JournalLine,
    ProofView,
    QuestionAfter,
    QuestionOption,
    QuestionView,
    VersionView,
    Visit,
    WaitingLine,
)
from debussy.kernel import clock
from debussy.kernel.caller import Caller, key, shown

OFF_BOARD = (
    "off-board",
    "Hors du board",
)  # the id and the label of the stage of the states a card went to that its board no longer declares

WEIGHED: tuple[EntryKind, ...] = ("artifact", "decision", "reply")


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

    @property
    def artifacts(self) -> dict[str, str]:
        return {t.id: t.label for t in self.types}


# ---------------------------------------------------------------------------------------------------------------- the lines


def deposit(card: int, at: str, actor: Caller, name: str, type: str, state: str) -> Entry:
    """The line of a file or a link deposited on a card as an artifact, the event (ADR 0060, D1): `name`, the name it was deposited with
    (a link's title), and its type, which the board folds; what it holds is its row in the module Artefact's table, at its place."""
    return Entry(card, at, actor, "artifact", name, data={"type": type}, state=state)


def filled(lines: Iterable[Entry], held: Mapping[int, Artifact]) -> list[Entry]:
    """A card's lines as its reads take them: each deposit's line filled with what its row holds (`held`, by place), as `deposited`
    reads it. A line with no row is left as it is (its data its own, as it was written before the table)."""
    return [replace(e, data=_data(a.deposit)) if e.kind == "artifact" and (a := held.get(e.id or 0)) else e for e in lines]


def _data(d: Deposit) -> dict[str, str]:
    data = {"type": d.type, "file": d.file}
    if d.url:
        data["url"] = d.url
    if d.set:
        data["set"] = d.set
    if d.interactive:
        data["interactive"] = "1"
    if d.questions:
        data["questions"] = json.dumps([_question_data(q) for q in d.questions], ensure_ascii=False)
    if d.plan:
        data["plan"] = json.dumps(_plan_data(d.plan), ensure_ascii=False)
    if d.shot:
        data.update(key=d.shot.key, config=d.shot.config, side=d.shot.side, ref=d.shot.ref)
        data.update(description=d.shot.description, expect=d.shot.expect, commit=d.commit, commit_at=d.commit_at)
    return data


def decision(card: int, at: str, actor: Caller, text: str, c: Choice, state: str) -> Entry:
    """The line of a decision taken on a card: `text`, the decision and its option in words, as the board names them now."""
    data = {"decision": c.decision, "option": c.option, "note": c.note, "green": "1" if c.green else ""}
    return Entry(card, at, actor, "decision", text, data=data, state=state)


def demand(card: int, at: str, actor: Caller, text: str, to: str, required: Sequence[str], optional: Sequence[str], state: str) -> Entry:
    """The line of a demand: `text`, the step it aims at (`to`) and the artifacts asked of it in words; the types required and optional,
    each a list of words separated by spaces, as the board folds them."""
    data = {"for": to, "required": " ".join(required), "optional": " ".join(optional)}
    return Entry(card, at, actor, "demand", text, data=data, state=state)


def answer(card: int, at: str, actor: Caller, text: str, r: Reply, state: str) -> Entry:
    """The line of a question answered (its kind: `reply`): `text`, the question and the answer in words."""
    data = {"artifact": str(r.artifact), "question": r.question, "option": r.option, "note": r.note}
    return Entry(card, at, actor, "reply", text, data=data, state=state)


def closing(card: int, at: str, actor: Caller, text: str, state: str) -> Entry:
    """The line of the closing word that comes with a batch of answers (its kind: `closing`): `text`, the word."""
    return Entry(card, at, actor, "closing", text, state=state)


def written(card: int, at: str, actor: Caller, kind: str, text: str, to: int, state: str) -> Entry:
    """The line of a kind its card's type declares: `text`; `to`, the place of the line it answers (0: none)."""
    return Entry(card, at, actor, kind, text, data={"to": str(to)} if to else {}, state=state)


def deposited(e: Entry) -> Deposit:
    questions = tuple(_question_of(q) for q in json.loads(e.data.get("questions", "[]")))
    x = e.data
    plan = _plan_of(json.loads(x["plan"])) if "plan" in x else None
    shot = Shot(x["key"], x.get("description", ""), x["side"], x["config"], x.get("expect", ""), x["ref"]) if "key" in x else None
    return Deposit(
        type=x["type"],
        file=x["file"],
        questions=questions,
        set=x.get("set", ""),
        url=x.get("url", ""),
        plan=plan,
        shot=shot,
        interactive=bool(x.get("interactive")),
        commit=x.get("commit", ""),
        commit_at=x.get("commit_at", ""),
    )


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
    """A line of the card's diff a comment is made on: the file, the line's number on `side`, its text (`anchor`) and the branch's last
    commit when it was made, so that the comment stays readable when the diff moves."""

    path: str
    line: int
    side: Literal["new", "old"]
    anchor: str
    commit: str


def commented(
    card: int, at: str, actor: Caller, text: str, artifact: int, validated: bool, state: str, line: int = 0, anchor: str = ""
) -> Entry:
    """The line of a comment on an artifact (its kind: `comment`): `text` (empty on a bare verdict), `validated` its verdict;
    `artifact`, its line; `line`, the line of its file the comment is made on (0: the artifact as a whole) and `anchor` that line's
    text, which keeps the comment readable when the file is pruned."""
    data = {
        "artifact": str(artifact),
        **({"validated": "1"} if validated else {}),
        **({"line": str(line), "anchor": anchor} if line else {}),
    }
    return Entry(card, at, actor, "comment", text, data=data, state=state)


def source_lines(text: str) -> list[str]:
    """The lines of a file's text, numbered from 1 by their place: what a comment's `line` counts, to serve a file and to check a comment."""
    return text.splitlines()


def line_said(name: str, line: int, anchor: str, text: str) -> str:
    """What the orchestrator is told of a comment on a line of a file."""
    return f"{name} ligne {line} (« {anchor} ») : « {text} »"


def diff_commented(card: int, at: str, actor: Caller, text: str, spot: Spot, state: str) -> Entry:
    """The line of a comment on a line of the diff (its kind: `comment`): it reads `path:line : comment`, its comment alone in `comment`."""
    data = {"path": spot.path, "line": str(spot.line), "side": spot.side, "anchor": spot.anchor, "commit": spot.commit}
    return Entry(card, at, actor, "comment", f"{spot.path}:{spot.line} : {text}", data={**data, "comment": text}, state=state)


def reviews(lines: Iterable[Entry], files: Sequence[FilePatch], names: Mapping[str, str]) -> dict[str, list[DiffComment]]:
    """The comments made on lines of the diff, by file, in the journal's order. One whose line is no longer in the diff (the branch
    moved) is `outdated`; one whose file is no longer in it is not shown here (it stays in the journal)."""
    found: dict[str, list[DiffComment]] = {f.path: [] for f in files}
    for e in lines:
        if e.kind != "comment" or "path" not in e.data or e.data["path"] not in found:
            continue
        x, side = e.data, e.data["side"]
        here = patch.locate(list(files), x["path"], "new" if side == "new" else "old", int(x["line"]))
        outdated = here is None or here[1].text != x["anchor"]
        found[x["path"]].append(
            DiffComment(
                line=int(x["line"]),
                side="new" if side == "new" else "old",
                text=x["comment"],
                at=e.at,
                actor=key(e.actor),
                actor_name=shown(e.actor, names),
                anchor=x["anchor"],
                outdated=outdated,
            )
        )
    return found


def review_message(card: int, title: str, branch: str, commit: str, spots: Sequence[tuple[Spot, str]]) -> str:
    """What a review tells the card's orchestrator, in one message: each comment as `path:line` and its text, grouped by file in the
    diff's order (`spots` come in it); a removed line says so."""
    lines = [f"Revue de ta carte {card} « {title} », sur la branche {branch} ({commit}) :"]
    lines += [f"- `{s.path}:{s.line}`{' (ligne supprimée)' if s.side == 'old' else ''} : {text}" for s, text in spots]
    return "\n".join(lines)


def _plan_data(p: Plan) -> dict[str, Any]:
    return {
        "axes": {a: list(v) for a, v in p.axes},
        "keys": [{"id": k.id, "label": k.label, "expect": k.expect, "configs": list(k.configs)} for k in p.keys],
    }


def _plan_of(x: dict[str, Any]) -> Plan:
    axes = tuple((a, tuple(v)) for a, v in x["axes"].items())
    return Plan(axes, tuple(Proof(k["id"], k["label"], k["expect"], tuple(k["configs"])) for k in x["keys"]))


def _question_data(q: Question) -> dict[str, Any]:
    return {
        "id": q.id,
        "text": q.text,
        "options": [list(o) for o in q.options],
        "context": q.context,
        "recommend": q.recommend,
        "why": q.why,
        "after": list(q.after) if q.after else None,
    }


def _question_of(x: dict[str, Any]) -> Question:
    options = tuple((str(o), str(label)) for o, label in x["options"])
    after = x.get("after")
    return Question(
        x["id"], x["text"], options, x.get("context", ""), x.get("recommend", ""), x.get("why", ""), (after[0], after[1]) if after else None
    )


# ---------------------------------------------------------------------------------------------------------------- the reads


def facts(state: str, lines: Iterable[Entry], type: str = "") -> Facts:
    """What a board reads of a card: where it is, its type, the place of the last deposit of each type of artifact, the last decision
    of each (its option, its place), the last demand for each step, and its lines (each with its kind and the place of the line it
    answers), by the journal's order. The board folds the deposits, the decisions and the demands (`board.fold`); the card says which
    line answers which."""
    found = list(lines)
    deposits, decisions, demands = fold(found)
    placed = tuple(Line(e.id, e.kind, answered(e)) for e in found if e.id is not None)
    at, open_ = _interactive(found, deposits)
    return Facts(
        state=state, type=type, deposits=deposits, decisions=decisions, demands=demands, lines=placed, interactive_at=at, unresolved=open_
    )


def _interactive(lines: Sequence[Entry], deposits: Mapping[str, int]) -> tuple[int, tuple[str, ...]]:
    """What suspends a verdict: the place of the last interactive deposit, and the types whose last deposit is interactive and not
    answered yet. A questionnaire is answered when each question it asks has an answer; any other deposit, when a line that answers
    (an answer to a question, a `prototype-answer`) comes after it."""
    flagged = {e.id: e for e in lines if e.kind == "artifact" and e.id is not None and e.data.get("interactive")}
    replies = [e.id for e in lines if e.id is not None and e.kind in ("reply", "prototype-answer")]
    chosen = {n: options_chosen(lines, n) for n in flagged}
    open_: list[str] = []
    for type, n in deposits.items():
        if (e := flagged.get(n)) is None:
            continue
        questions = deposited(e).questions
        waits = any(q.id not in chosen[n] for q in applicable(questions, chosen[n])) if questions else not any(r > n for r in replies)
        if waits:
            open_.append(type)
    return max(flagged, default=0), tuple(open_)


def artifacts(lines: Iterable[Entry], words: Words, names: Mapping[str, str] | None = None) -> list[ArtifactView]:
    """The files deposited on a card, in the journal's order, each type as its board names it now, a questionnaire's questions each
    with its last answer."""
    found = list(lines)
    notes = _notes(found, names or {})
    return [_artifact(e, words, names or {}, notes) for e in found if e.kind == "artifact"]


@dataclass(frozen=True)
class Notes:
    """What the Director said on deposits: the last answer to each question (by its questionnaire's line and its id) and the comments
    on each capture (by its line)."""

    replies: Mapping[tuple[int, str], AnswerView]
    comments: Mapping[int, list[CommentView]]
    pruned: frozenset[int] = frozenset()


def _notes(lines: Iterable[Entry], names: Mapping[str, str]) -> Notes:
    found = list(lines)
    comments: dict[int, list[CommentView]] = {}
    for e in found:
        if e.kind == "comment" and "artifact" in e.data:
            comments.setdefault(int(e.data["artifact"]), []).append(
                CommentView(
                    text=e.text,
                    validated=bool(e.data.get("validated")),
                    line=int(e.data.get("line", 0)),
                    anchor=e.data.get("anchor", ""),
                    at=e.at,
                    actor=key(e.actor),
                    actor_name=shown(e.actor, names),
                )
            )
    return Notes(_replies(found, names), comments, pruned(found))


def _artifact(e: Entry, words: Words, names: Mapping[str, str], notes: Notes) -> ArtifactView:
    d = deposited(e)
    n = e.id or 0
    chosen = {q.id: a.option for q in d.questions if (a := notes.replies.get((n, q.id)))}
    asked = {q.id for q in applicable(d.questions, chosen)}
    questions = [
        QuestionView(
            id=q.id,
            text=q.text,
            context=q.context,
            options=[QuestionOption(id=o, label=label) for o, label in q.options],
            recommend=q.recommend,
            why=q.why,
            after=QuestionAfter(question=q.after[0], option=q.after[1]) if q.after else None,
            asked=q.id in asked,
            answer=notes.replies.get((n, q.id)),
        )
        for q in d.questions
    ]
    label = words.artifacts.get(d.type, d.type)
    shot = d.shot or Shot("", "", "")
    return ArtifactView(
        id=n,
        type=d.type,
        label=label,
        name=e.text,
        url=d.url,
        at=e.at,
        actor=key(e.actor),
        actor_name=shown(e.actor, names),
        actor_kind=e.actor.kind,
        questions=questions,
        plan=d.plan is not None,
        key=shot.key,
        config=shot.config,
        side=shot.side,
        ref=shot.ref,
        description=shot.description,
        expect=shot.expect,
        commit=d.commit,
        commit_at=d.commit_at,
        comments=notes.comments.get(n, []),
        pruned=n in notes.pruned,
    )


def pruned(lines: Iterable[Entry]) -> frozenset[int]:
    """The lines of the artifacts whose files pruning dropped: what each line `pruned` of the journal names (`data.lines`, comma by comma)."""
    return frozenset(int(n) for e in lines if e.kind == "pruned" for n in e.data.get("lines", "").split(",") if n)


def _replies(lines: Iterable[Entry], names: Mapping[str, str]) -> dict[tuple[int, str], AnswerView]:
    """The last answer to each question, by its questionnaire's line and its id."""
    asked: dict[int, tuple[Question, ...]] = {}
    out: dict[tuple[int, str], AnswerView] = {}
    for e in lines:
        if e.kind == "artifact" and e.id is not None:
            asked[e.id] = deposited(e).questions
        elif e.kind == "reply":
            r = replied(e)
            q = next((x for x in asked.get(r.artifact, ()) if x.id == r.question), None)
            label = (q.option(r.option) if q else None) or r.option
            out[(r.artifact, r.question)] = AnswerView(
                option=r.option, label=label, note=r.note, at=e.at, actor=key(e.actor), actor_name=shown(e.actor, names)
            )
    return out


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


def groups(lines: Iterable[Entry], words: Words, names: Mapping[str, str], awaited: Iterable[DecisionView] = ()) -> list[ArtifactGroup]:
    """A card's artifacts by category (its board's `group`, in the order it first comes) and type (in the board's order; a type it no
    longer declares, after), every type it declares even with nothing deposited, but an optional one, which comes with its first deposit
    (a category left with no type is omitted): each with its versions, whether a decision awaited is taken on it, and how many questions
    of its current version are asked, answered and open."""
    found = list(lines)
    notes = _notes(found, names)
    asked = {t for x in awaited for t in x.on}
    declared = {t.id: t for t in words.types}
    seen = [t.id for t in words.types]
    for e in found:
        if e.kind == "artifact" and (t := deposited(e).type) not in seen:
            seen.append(t)
    by: dict[str, list[ArtifactsOfType]] = {}
    placed = {e.id: e for e in found if e.id is not None}
    shelved = artifact_versions(held(found), seals(found, words))
    for t in seen:
        a = declared.get(t)
        versions = _versions(t, shelved.get(t, []), placed, words, names, notes)
        current = versions[-1] if versions and versions[-1].decision is None else None
        posed = [q for d in current.deposits for q in d.questions if q.asked] if current else []
        count = sum(len(v.deposits) for v in versions)
        if a and a.optional and not count:
            continue
        shelf = ArtifactsOfType(
            type=t,
            label=a.label if a else t,
            form=a.form if a else "file",
            description=a.description if a else "",
            count=count,
            awaited=t in asked,
            open=sum(1 for q in posed if q.answer is None),
            questions=len(posed),
            answered=sum(1 for q in posed if q.answer is not None),
            versions=versions,
        )
        by.setdefault(a.group if a else "", []).append(shelf)
    return [ArtifactGroup(label=g, types=ts) for g, ts in by.items()]


def held(lines: Iterable[Entry]) -> list[Artifact]:
    """A card's deposits, as Artefact reads them, from its lines (each filled from its row)."""
    return [Artifact(e.id, e.at, e.actor, e.text, deposited(e)) for e in lines if e.kind == "artifact" and e.id is not None]


def seals(lines: Iterable[Entry], words: Words) -> dict[int, tuple[str, ...]]:
    """The places that close a version, with the types each closes: a card's decisions, on what its board says each is taken on."""
    return {e.id: words.decisions.get(chosen(e).decision, ()) for e in lines if e.kind == "decision" and e.id is not None}


def _versions(
    type: str, found: Sequence[Version], lines: Mapping[int, Entry], words: Words, names: Mapping[str, str], notes: Notes
) -> list[VersionView]:
    """The views of a type's versions (`artifact.versions`, the rule), each with the decision that closed it and what its captures
    prove."""
    out: list[VersionView] = []
    for n, v in enumerate(found, 1):
        first = v.artifacts[0].deposit
        deposits = [_artifact(lines[a.place], words, names, notes) for a in v.artifacts]
        plan = next((a.deposit.plan for a in reversed(v.artifacts) if a.deposit.plan), None)  # a version from before: its manifest's
        proofs = _proofs(plan, deposits)
        out.append(
            VersionView(
                n=n,
                deposits=deposits,
                commit=first.commit,
                commit_at=first.commit_at,
                decision=taken(lines[v.closed], names) if v.closed else None,
                proofs=proofs,
                validated=sum(p.validated for p in proofs),
            )
        )
    return out


def _proofs(plan: Plan | None, deposits: Sequence[ArtifactView]) -> list[ProofView]:
    """What a version's captures prove, key by key and config by config, with the last capture of each side. A plan from before asks
    first (what it asks and nothing shows is missing); the keys the captures bring follow, in the order they came, each labelled and
    told what to expect by its latest capture. A key and config are validated when a capture of theirs, on either side, holds a verdict."""
    last = {(d.key, d.config, d.side): d for d in deposits if d.side}
    latest = {(d.key, d.config): d for d in deposits if d.side}
    asked = [(k.id, c, k.label, k.expect) for k in plan.keys for c in k.configs] if plan else []
    seen = {(k, c) for k, c, _, _ in asked}
    asked += [(k, c, d.description, d.expect) for (k, c), d in latest.items() if (k, c) not in seen]
    validated = {(d.key, d.config) for d in deposits if d.side and any(c.validated for c in d.comments)}
    return [
        ProofView(
            key=k,
            label=label,
            expect=expect,
            config=c,
            validated=(k, c) in validated,
            before=last.get((k, c, "before")),
            after=last.get((k, c, "after")),
        )
        for k, c, label, expect in asked
    ]


def since(lines: Iterable[Entry]) -> str:
    """When the card entered the state it is at: its last `state` line (empty: it has none)."""
    return next((e.at for e in reversed(list(lines)) if e.kind == "state"), "")


def course(lines: Iterable[Entry], words: Words, state: str, now: str) -> list[CourseStage]:
    """The card's course on its board: a stage per column, in order, each with its states as steps (and the states the card went to
    that its board no longer declares, in a last stage), the card's visits (from its `state` lines), the time it spent there (to `now`
    for the current one), and whether it is there, was there, or never went. A stage is current, visited or never as its steps say."""
    moves = [e for e in lines if e.kind == "state"]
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

    out = [stage(c.id, c.label, c.states) for c in words.columns]
    if strays := [s for s in visits if s not in words.states]:
        out.append(stage(*OFF_BOARD, strays))
    return out


def awaiting(found: Iterable[DecisionView], lines: Iterable[Entry], words: Words, names: Mapping[str, str], now: str) -> list[AwaitedView]:
    """The decisions a card awaits (its board says which), each with the deposits it is taken on (the current version of each type of
    its `on`), since when (the last of them) and for how long now."""
    all_lines = list(lines)
    shelves = {s.type: s for g in groups(all_lines, words, names) for s in g.types}
    out: list[AwaitedView] = []
    for x in found:
        deposits = [d for t in x.on if (s := shelves.get(t)) and s.versions for d in s.versions[-1].deposits]
        at = max((d.at for d in deposits), default="")
        out.append(AwaitedView(**x.model_dump(), since=at, waiting=_seconds(at, now) if at else 0, deposits=deposits))
    return out


def waiting(found: Iterable[WaitingView], lines: Iterable[Entry], names: Mapping[str, str]) -> list[WaitingLine]:
    """The lines of the card's journal that wait for an answer (its board says which), each with what it says, when and by whom; one
    the journal does not hold is left out (as `awaiting_since` leaves it out)."""
    said = {e.id: e for e in lines if e.id is not None}
    return [
        WaitingLine(**w.model_dump(), text=e.text, at=e.at, actor=key(e.actor), actor_name=shown(e.actor, names))
        for w in found
        if (e := said.get(w.id)) is not None
    ]


def options_chosen(lines: Iterable[Entry], artifact: int) -> dict[str, str]:
    """The last answer to each question of a questionnaire (its line in the journal): the option chosen, empty for a free answer."""
    return {r.question: r.option for r in (replied(e) for e in lines if e.kind == "reply") if r.artifact == artifact}


def unanswered(lines: Iterable[Entry], deposits: Iterable[int]) -> list[int]:
    """The places of the questionnaires, among the current deposits of a card (`Facts.deposits` values), that still have a question with
    no answer: what makes the Director awaited (ADR 0025, D3), until each question that is asked has one (D2 bis: one whose condition is
    not met is not asked). In the journal's order."""
    found = list(lines)
    current = set(deposits)
    chosen = {n: options_chosen(found, n) for n in current}
    return [
        e.id
        for e in found
        if e.id in current
        and e.kind == "artifact"
        and any(q.id not in chosen.get(e.id, {}) for q in applicable(deposited(e).questions, chosen.get(e.id, {})))
    ]


def waited(lines: Iterable[Entry], words: Words) -> int:
    """How long, in seconds, the Director took over the decisions they took: from the last deposit each is taken on to the decision."""
    last: dict[str, str] = {}
    total = 0
    for e in lines:
        if e.kind == "artifact":
            last[e.data["type"]] = e.at
        elif e.kind == "decision" and e.actor.kind == "director":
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
        c = cards[e.card]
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
            line = line.model_copy(update={"artifact": t, "label": w.artifacts.get(t, t)})
        elif e.kind == "decision":
            x = chosen(e)
            line = line.model_copy(update={"decision": x.decision, "option": x.option, "green": x.green, "note": x.note})
        elif e.kind == "reply":
            r = replied(e)
            line = line.model_copy(update={"option": r.option, "note": r.note})
        elif e.kind in w.kinds:
            line = line.model_copy(update={"label": w.kinds[e.kind]})
        out.append(line)
    return out


def _seconds(start: str, end: str) -> int:
    """The seconds between two stamps of the ledger (`2026-11-09T10:17:00Z`); none when one cannot be read."""
    try:
        return max(0, int(clock.seconds(start, end)))
    except ValueError:
        return 0
