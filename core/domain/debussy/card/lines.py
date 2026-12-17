"""lines: what `Cards.write` is asked, a line of a card's journal, one type per kind (`views.Writes`). Pure.

    Write(kind="question", text="…")            a line of a kind the card's type declares; `to`, the line it answers
    Decide(decision="framing", option="go")     the Director's decision, one its board declares; `ask`, a demand with it
    Ask(required=["shots"])                     what the Director asks for a step ahead of the card
    Walk(artifact=8, step=2)                    the Director validates (`on=False`: reopens) a step of a walkthrough, the core's kind `walk`
    Progress(text="Plan validé")                where the card is, the core's kind `progress`
    Branch(head="fix/x")                        the head and the base its diff is read on in a repository
    Comment(artifact=8, text="…")               a comment on an artifact the card holds; `Comments`, a send of several
    ReviewComment(path="a.py", line=3, text="…")  a comment on lines of the card's diff; `Review`, several
    Answer(artifact=7, question="q", option="a")  an answer to a question of a questionnaire; `Answers`, several and a closing word
    Measure(tree, report, timings, suite)              the card's tree measured, the core's kind `measured` (the one line defined here: it
                                                carries a tree of the module Git, which no route takes)

What a line says of itself is held here, before the ledger is read: `permitted(line, caller)`, who may write it (`DIRECTORS`, the
one table: a decision and a demand are the Director's alone, refused before the caller's own card is asked), `sent(line)`, one
comment or answer as a send of one, and `checked(line, caller)`, the line as it is kept (a text trimmed and bounded, a branch's exact
names, a send's size, a comment's shape). So is each kind's rule on what the service read of the card and hands over: a comment on
what it is made on (`remark`: a box, a line, the whole, a zone of a capture or of a prototype, a mark, a function each), a review's comments on the diff
(`spotted`), an answer on its questionnaire (`answered`); and the words a line is written and told in (`demand_text`,
`decision_told`, `demand_told`, `comments_told`, `answers_told`). The reads and the writes are the service's, in its transaction."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, replace
from functools import partial
from typing import Any, Literal

from debussy.artifact import FORMS, Artifact, Mark, Step, Zone, applicable
from debussy.card import journal as j
from debussy.card.model import ANCHOR_MAX, COMMENT_MAX, LINE_MAX, REVIEW_MAX, TEXT_MAX, checked_progress, checked_ref
from debussy.card.views import (
    Answer,
    Answers,
    Ask,
    Branch,
    Comment,
    Comments,
    Decide,
    JournalLine,
    Progress,
    Review,
    ReviewComment,
    Walk,
    Write,
    Writes,
)
from debussy.cycle import GateView
from debussy.git import FilePatch, Tree, locate
from debussy.journal import Entry
from debussy.kernel.caller import Caller, is_director
from debussy.kernel.errors import DomainError, invalid, not_found, refused
from debussy.session import Attachment

DIRECTORS: Mapping[type, str] = {  # the kinds only the Director writes, and what a session that tries is told
    Decide: "une décision est prise par le Directeur seul : une session la demande",
    Ask: "une demande d'artefacts se pose par le Directeur seul",
    Walk: "une étape de visite se valide par le Directeur seul",
}


@dataclass(frozen=True)
class Measure(Writes[JournalLine]):
    """The card's tree measured (ADR 0072): a line of the core's kind `measured`, written from `tree`, what its caller read where the
    tests ran (pure data, no path), and told to no one. `report` is the text of the repository's report of named numbers: kept
    without being interpreted, a value that is no finite number ignored, a text that cannot be read noted on the line. `timings`
    are the seconds each step of the suite took, by step, and `total`: kept as `time.<name>`, the one figure two measures of the
    same tree do not share."""

    tree: Tree
    report: str | None = None
    timings: Mapping[str, float] | None = None
    suite: Literal["fast", "full"] = (
        "full"  # the fast track of `debussy test --fast` is "fast"; every other step, a board's own included, "full"
    )


def permitted(line: Writes[object], caller: Caller) -> None:
    """A decision and a demand are the Director's: a session is refused, its own card's included (ADR 0065, D6)."""
    if (why := DIRECTORS.get(type(line))) and not is_director(caller):
        raise refused("DIRECTOR_ONLY", why)


def sent(line: Writes[object]) -> Writes[object]:
    """The line as its kind's rule takes it: one comment, one comment of a review, one answer is a send of one."""
    if isinstance(line, Comment):
        return Comments(comments=[line])
    if isinstance(line, ReviewComment):
        return Review(comments=[line])
    if isinstance(line, Answer):
        return Answers(answers=[line])
    return line


def checked[L: Writes[object]](line: L, caller: Caller) -> L:
    """The line with its values as they are kept, or refused: a text trimmed and bounded, a branch's names exact and apart, a send
    of the size its kind takes, each comment of the shape its place takes (a mark is the Director's)."""
    if isinstance(line, Comments):
        _checked_comments(line.comments, caller)
    if isinstance(line, Decide) and line.comments:
        _checked_comments(line.comments, caller)
    if isinstance(line, Decide) and len(line.review) > REVIEW_MAX:
        raise invalid("REVIEW", f"un lot de revue : {REVIEW_MAX} commentaires au plus, pas {len(line.review)}")
    if isinstance(line, Review):
        if not line.comments:
            raise invalid("REVIEW", "un lot de revue porte au moins un commentaire")
        if len(line.comments) > REVIEW_MAX:
            raise invalid("REVIEW", f"un lot de revue : {REVIEW_MAX} commentaires au plus, pas {len(line.comments)}")
    if isinstance(line, Answers) and not line.answers:
        raise invalid("ANSWER", "un envoi de réponses en porte au moins une")
    if isinstance(line, Write):
        text = line.text.strip()
        if not text or len(text) > LINE_MAX:
            raise invalid("TEXT", f"une ligne de journal : un texte de 1 à {LINE_MAX} caractères")
        return line.model_copy(update={"text": text})
    if isinstance(line, Progress):
        return line.model_copy(update={"text": checked_progress(line.text)})
    if isinstance(line, Branch):
        head = checked_ref(line.head)
        base = checked_ref(line.base) if line.base.strip() else ""
        if base == head:
            raise invalid("BRANCH", "la base et la tête sont la même branche : il n'y aurait rien à comparer")
        return line.model_copy(update={"head": head, "base": base, "repository": line.repository.strip()})
    return line


def demand_text(
    step: str, required: Sequence[str], optional: Sequence[str], labels: Mapping[str, str], briefs: Sequence[str], note: str = ""
) -> str:
    """What a demand's line says: the step it aims at (its label; "sans étape" for a wish), each type of artifact asked in the board's
    words, required or optional, the Director's note on one line when there is one, then the brief of each."""
    words = [f"« {labels[a]} » (obligatoire)" for a in required] + [f"« {labels[a]} » (facultatif)" for a in optional]
    aim = f"pour « {step} »" if step else "sans étape"
    said = " ".join(note.split())
    return "\n".join([f"{aim} : {', '.join(words)}", *([f"Note : {said}"] if said else []), *briefs])


def demand_told(text: str) -> str:
    """What the card's handler is told of a demand: its line."""
    return f"Demande, {text}."


def gates_opened(before: Sequence[GateView], after: Sequence[GateView]) -> str:
    """The line that says which gates a write opened: those open after it that were not before. A fact, not an order."""
    was = {g.state for g in before if g.open}
    states = [g.state for g in after if g.open and g.state not in was]
    if not states:
        return "Elle n'ouvre aucune gate."
    if len(states) == 1:
        return f"Elle ouvre la gate de {states[0]}."
    return f"Elle ouvre les gates de {', '.join(states[:-1])} et {states[-1]}."


def decision_told(
    taken: str, green: bool, note: str, asked: str = "", before: Sequence[GateView] = (), after: Sequence[GateView] = ()
) -> str:
    """What the card's handler is told of a decision: the decision and its option in words, whether it is green, its note, the gates it
    opened (`gates_opened`, from the card's gates before and after it) and the demand written with it (`asked`, its line; empty: none)."""
    text = f"Décision, {taken}" + (" (verte)" if green else "") + "."
    text += f"\nNote : {note}" if note else ""
    text += f"\n{gates_opened(before, after)}"
    return text + (f"\n{demand_told(asked)}" if asked else "")


# ------------------------------------------------------------------------------------------------ comments on artifacts


def _checked_comments(batch: Sequence[Comment], caller: Caller) -> None:
    """A send of comments as it may be written, whatever the card holds: its size, then each comment's shape (a text, a mark or
    both; a mark is the Director's, on a capture or a line; a zone and a box take a text alone; a range goes forward), one mark at
    most for a place: a capture, or a line of a text."""
    if not batch:
        raise invalid("COMMENT", "un envoi de retours en porte au moins un")
    if len(batch) > COMMENT_MAX:
        raise invalid("COMMENT", f"un envoi de retours : {COMMENT_MAX} commentaires au plus, pas {len(batch)}")
    for r in batch:
        if len(r.text.strip()) > TEXT_MAX:
            raise invalid("TEXT", f"un commentaire : {TEXT_MAX} caractères au plus")
        if not r.text.strip() and not r.mark:
            raise invalid("COMMENT", "un retour porte un texte, une appréciation, ou les deux")
        if r.mark and not is_director(caller):
            raise refused("NOT_YOURS", "seul le Directeur donne une appréciation : sur une capture ou sur une ligne d'un texte")
        if r.frame and not r.zone:
            raise invalid("COMMENT", "la taille du cadre va avec une zone : sans zone, elle ne dit rien")
        if r.zone and (r.mark or r.line or r.end_line or r.box or not r.text.strip()):
            raise invalid("COMMENT", "le commentaire d'une zone est un texte : ni appréciation, ni ligne, ni boîte")
        if r.box and (r.mark or r.line or r.end_line or not r.text.strip()):
            raise invalid("COMMENT", "le commentaire d'une boîte est un texte : ni appréciation, ni ligne")
        if r.excerpt.strip() and (not r.line or r.mark or len(r.excerpt) > ANCHOR_MAX):
            raise invalid(
                "COMMENT_EXCERPT", f"les mots d'un commentaire : sur une ligne, sans appréciation, {ANCHOR_MAX} caractères au plus"
            )
        if r.nth is not None and not r.excerpt.strip():
            raise invalid("COMMENT_EXCERPT", "le rang d'une occurrence va avec les mots d'un commentaire : sans eux, il ne dit rien")
        if (r.end_line is not None and r.end_line < r.line) or (r.end_line is not None and not r.line):
            raise invalid("COMMENT_LINE", "une plage va d'une ligne de départ (à partir de 1) à une ligne de fin qui ne la précède pas")
    marked = [(r.artifact, r.line) for r in batch if r.mark]  # line 0: the capture, one key and config at one commit
    if len(marked) != len(set(marked)):
        raise invalid("COMMENT", "un envoi porte une appréciation au plus pour un même emplacement : une capture, une ligne")


@dataclass(frozen=True)
class Stamp:
    """What every line of a send shares: its card and the state it is at, when and by whom it is written."""

    card: int
    at: str
    actor: Caller
    state: str


@dataclass(frozen=True)
class Remark:
    """A comment as it is written and told: the line its journal takes, what its handler is told of it, and what it is made on."""

    entry: Entry
    said: str
    on: Literal["box", "line", "whole", "zone", "mark"]
    mark: Mark | None = None
    path_as: str = ""  # the word the file's path is told under, when it is told: `capture` or `prototype`


def remark(
    s: Stamp,
    r: Comment,
    a: Artifact | None,
    source: Sequence[str],
    form: Callable[[str], str],
    files: Sequence[str],
    recall: tuple[int, Mark] | None = None,
    version: Callable[[Artifact], int] = lambda a: 0,
) -> Remark:
    """A comment checked against what the card holds, and what it says: on a box of a dag, on a line or a range of a file's text
    (`source`, its lines), on an artifact as a whole, on a zone of a capture, or a mark on a capture. `a`: the artifact at the
    comment's place, None when there is none; `form`: the form of a type of artifact on the card's board; `files`: those kept for it;
    `recall`: the version and mark the proposal on a line had before; `version`: the rank of the version an artifact stands in, read only
    for a zone of a prototype."""
    line = partial(j.commented, s.card, s.at, s.actor, r.text.strip(), r.artifact, state=s.state, files=files)
    if r.box:
        return _on_box(s, r, a, line)
    if r.line:
        return _on_line(s, r, a, source, line, recall)
    if a is None:
        raise not_found("CAPTURE", f"carte {s.card} : pas d'artefact à la ligne {r.artifact}")
    if (shot := a.deposit.shot) is None:
        if r.zone and FORMS[form(a.deposit.type)].frame:
            return _on_frame(r, r.zone, a, version(a), line)
        return _on_whole(s, r, a, form, line)
    if r.frame:
        raise invalid(
            "COMMENT_FORM",
            f"carte {s.card} : l'artefact {r.artifact} est une capture : sa zone est en proportions de l'image, sans taille de cadre",
        )
    where = (shot.key, shot.config, a.deposit.commit)  # the capture of one place: its key and config at a commit
    return _on_zone(r, where, shot.side, r.zone, line) if r.zone else _on_mark(r, where, shot.expect, line)


def _on_box(s: Stamp, r: Comment, a: Artifact | None, line: Callable[..., Entry]) -> Remark:
    """On a box of a dag: the box is one of the artifact's; it sends nothing and settles nothing."""
    node = next((n for n in a.deposit.nodes if n.id == r.box), None) if a else None
    if node is None:
        raise invalid("COMMENT_BOX", f"carte {s.card} : pas de boîte {r.box!r} dans l'artefact {r.artifact} (un DAG)")
    return Remark(line(mark=None, box=node.id), f"Commentaire, boîte `{node.id}` « {node.label} » : {r.text.strip()}", "box")


def _on_line(
    s: Stamp, r: Comment, a: Artifact | None, source: Sequence[str], line: Callable[..., Entry], recall: tuple[int, Mark] | None = None
) -> Remark:
    """On a line, or a range of lines, of a file's text: the lines are in the file, and the first one's text is kept with it."""
    end = r.end_line or r.line
    if end > len(source):
        raise invalid("COMMENT_LINE", f"carte {s.card} : l'artefact {r.artifact} n'a pas de ligne {end} ({len(source)} lignes)")
    anchor = source[r.line - 1][:TEXT_MAX]
    name = a.name if a else ""
    excerpt = r.excerpt if r.excerpt.strip() else ""
    nth = r.nth or 1
    entry = line(mark=r.mark, line=r.line, anchor=anchor, end=end, name=name, excerpt=excerpt, nth=nth)
    marker = next((x.id for x in a.deposit.proposals if x.line == r.line), "") if a else ""
    return Remark(entry, j.line_said(name, r.line, anchor, r.text.strip(), end, r.mark, marker, recall, excerpt, nth), "line", r.mark)


def _on_whole(s: Stamp, r: Comment, a: Artifact, form: Callable[[str], str], line: Callable[..., Entry]) -> Remark:
    """On anything but a capture or a prototype, as a whole: a text and no verdict, no zone; a questionnaire is answered, not commented."""
    if r.zone:
        raise invalid(
            "COMMENT_FORM", f"carte {s.card} : l'artefact {r.artifact} n'est ni une capture ni un prototype, il n'a pas de zone à commenter"
        )
    if r.mark:
        raise invalid("COMMENT", "une appréciation porte sur une capture : on n'apprécie pas un autre artefact")
    if not FORMS[form(a.deposit.type)].commented:
        raise invalid("COMMENT_FORM", f"carte {s.card} : l'artefact {r.artifact} est un questionnaire : on y répond, on ne le commente pas")
    return Remark(line(mark=None, name=a.name), j.whole_said(a.name, a.deposit.url, r.text.strip()), "whole")


def _on_zone(r: Comment, where: tuple[str, str, str], side: str, zone: Zone, line: Callable[..., Entry]) -> Remark:
    """On a place of a capture (`where`): its side and commit are the capture's; the line says the capture and where."""
    said = partial(j.zone_said, *where, side, zone, r.text.strip())
    return Remark(line(mark=None, zone=zone, said=said(quote=False)), said(), "zone", path_as="capture")


def _on_frame(r: Comment, zone: Zone, a: Artifact, version: int, line: Callable[..., Entry]) -> Remark:
    """On a place of a prototype's frame as it was shown: its name and version are the deposit's, the size of the frame is the one given."""
    said = partial(j.frame_said, a.name, version, r.frame, zone, r.text.strip())
    return Remark(line(mark=None, zone=zone, said=said(quote=False), frame=r.frame, name=a.name), said(), "zone", path_as="prototype")


def _on_mark(r: Comment, where: tuple[str, str, str], expect: str, line: Callable[..., Entry]) -> Remark:
    """On a capture (`where`): a text, the Director's mark, or both; an `adjust` says what was expected, when the capture says."""
    return Remark(line(mark=r.mark), j.mark_said(*where, r.mark, expect, r.text.strip()), "mark", r.mark)


def returned_note(summary: str, said: Sequence[str]) -> str:
    """The note of a decision that carries comments: the summary, then a dash for each comment (what it says, no paths)."""
    return "\n".join([s for s in (summary.strip(),) if s] + [f"- {t}" for t in said])


def comments_told(spoken: Sequence[str], made: Sequence[Remark], decided: bool = False) -> str:
    """What the card's handler is told of a send of comments, once: each one (`spoken`: what it says, then where its files are),
    and what an `adjust` means when one is on a capture (a line's mark says its own word); boxes only: each line already says whose
    it is and where."""
    if all(m.on == "box" for m in made):
        return "\n".join(spoken)
    adjusted = any(m.on == "mark" and m.mark == "adjust" for m in made)
    return "Retour :\n" + "\n".join(f"- {t}" for t in spoken) + (f"\n\n{j.ADJUST_NOTE if decided else j.ADJUST_TOLD}" if adjusted else "")


# ------------------------------------------------------------------------------------- comments on lines of the diff


@dataclass(frozen=True)
class Spotted:
    """A comment of a review with its place in the diff: where it stands in the diff's order, the lines it is made on, its text
    and the files sent with it."""

    place: tuple[int, int]
    spot: j.Spot
    text: str
    files: Sequence[Attachment]


def _read(card: int, branch: str, gap: str) -> None:
    """A diff to place lines in: the card has a branch that was read, else refused `DIFF_FILE` with what stopped the read."""
    if not branch:
        raise invalid("DIFF_FILE", f"carte {card} : {gap or 'pas de branche'}, rien à relire")


def _no_file(who: str, path: str, branch: str, gap: str) -> DomainError:
    """What is said of a file the diff of `branch` does not hold, by `who` (« commentaire 2 », « étape 1, ancre a.py:3 »)."""
    return invalid("DIFF_FILE", f"{who} : {path} n'est pas dans le diff de la branche {branch}{f' ({gap})' if gap else ''}")


def _placed(
    who: str, files: Sequence[FilePatch], path: str, side: Literal["new", "old"], line: int, end: int
) -> tuple[tuple[int, int], Sequence[Any]]:
    """Where lines `line` to `end` of `path` stand in the diff (`locate`), or refused `DIFF_LINE` by `who`: the rule of a review comment
    and of a walkthrough's anchor."""
    if (at := locate(files, path, side, line, end)) is None:
        what = f"de ligne {line}" if end == line else f"les lignes {line} à {end}"
        raise invalid("DIFF_LINE", f"{who} : {path} n'a pas {what} ({side}) dans le diff de la branche")
    return at


def spotted(
    card: int,
    batch: Sequence[ReviewComment],
    branch: str,
    files: Sequence[FilePatch],
    commit: str,
    gap: str,
    ranks: Sequence[int] = (),
) -> list[Spotted]:
    """Each comment of a review checked against the diff of the card's branch as it was just read (`branch`, `files`, `commit`;
    `gap`: what stopped the read, in words): a text, a file of the diff, lines the side holds (none for a comment on the file: `line` 0).
    `ranks`: the place of each comment in the whole send when `batch` is only the part read on one pull request (card 319): a refusal says
    « commentaire n » by it."""
    _read(card, branch, gap)
    found = []
    for n, x in zip(ranks or range(1, len(batch) + 1), batch, strict=True):
        text = x.text.strip()
        if not text or len(text) > TEXT_MAX:
            raise invalid("TEXT", f"commentaire {n} : un texte de 1 à {TEXT_MAX} caractères")
        who = f"commentaire {n}"
        if x.path not in {f.path for f in files}:
            raise _no_file(who, x.path, branch, gap)
        if x.line == 0:  # the file: no end, no side, no lines to find (and the cut of a long file does not matter)
            if x.end_line or x.side == "old":
                raise invalid("DIFF_LINE", f"{who} : un commentaire de fichier n'a ni fin ni côté")
            at_file = next(i for i, f in enumerate(files) if f.path == x.path)
            found.append(Spotted((at_file, -1), j.Spot(x.path, 0, "new", "", commit, 0), text, x.files))
            continue
        end = x.end_line or x.line
        at = _placed(who, files, x.path, x.side, x.line, end)
        found.append(Spotted(at[0], j.Spot(x.path, x.line, x.side, j.anchor(r.text for r in at[1]), commit, end), text, x.files))
    return found


# ------------------------------------------------------------------------------------- answers to a questionnaire


def answered(card: int, req: Answer, chosen: Mapping[str, str], held: Mapping[int, Artifact]) -> tuple[str, str]:
    """An answer checked against its questionnaire: what it says in words, and its note when an option came with it (else empty).
    A question whose condition is not met, given the answers `chosen` (the send's with the earlier ones), is refused."""
    note = req.note.strip()
    questions = x.deposit.every_question if (x := held.get(req.artifact)) else ()
    if not questions:
        raise not_found("QUESTIONNAIRE", f"carte {card} : pas de questionnaire à la ligne {req.artifact}")
    q = next((x for x in questions if x.id == req.question), None)
    if q is None:
        raise invalid("QUESTION", f"le questionnaire n'a pas de question {req.question!r} : {', '.join(x.id for x in questions)}")
    if q.id not in {x.id for x in applicable(questions, chosen)}:
        parent, option = q.after or ("", "")
        raise invalid("QUESTION", f"la question « {q.text} » n'est posée que si « {parent} » a pour réponse {option!r}")
    label = q.option(req.option) if req.option else ""
    if label is None:
        raise invalid("OPTION", f"la question « {q.text} » n'a pas d'option {req.option!r} : {', '.join(o for o, _ in q.options)}")
    if not label and not note:
        raise invalid("ANSWER", "une réponse choisit une option, écrit une note, ou les deux")
    return f"{q.text} : {label or note}", note if label else ""


def answers_told(said: Sequence[tuple[str, str]], word: str, due: str, box: str = "") -> str:
    """What the card's handler is told of a send of answers, once: each answer in words with its note (`said`), what the card's
    decisions will be taken on (`due`), the Director's closing `word`; `box`: what a box sent says instead, its word within."""
    if box:
        body = box
    elif len(said) == 1:
        body = f"Réponse, {said[0][0]}." + (f"\nNote : {said[0][1]}" if said[0][1] else "")
    else:
        body = "Réponses :\n" + "\n".join(f"- {t}" + (f"\n  Note : {n}" if n else "") for t, n in said)
    body += f"\n{due}" if due else ""
    return body + (f"\nMessage du Directeur : {word}" if word and not box else "")


# ------------------------------------------------------------------------------------------ a walkthrough's anchors


def told(card: int, steps: Sequence[Step], branch: str, files: Sequence[FilePatch], gap: str) -> tuple[Step, ...]:
    """The steps of a walkthrough with each anchor checked against the diff of the card's branch as it was just read (`branch`, `files`;
    `gap`: what stopped the read, in words) and printed: its `text` is the lines it designates (`journal.anchor`). A refusal names the
    step and the anchor, as a review names its comment."""
    _read(card, branch, gap)
    out = []
    for n, step in enumerate(steps, 1):
        anchors = []
        for a in step.anchors:
            where = f"{a.path}:{a.line}" + (f"-{a.end}" if a.end > a.line else "") + (" old" if a.side == "old" else "")
            who = f"étape {n}, ancre {where}"
            if a.path not in {f.path for f in files}:
                raise _no_file(who, a.path, branch, gap)
            at = _placed(who, files, a.path, "old" if a.side == "old" else "new", a.line, a.end)
            anchors.append(replace(a, text=j.anchor(r.text for r in at[1])))
        out.append(replace(step, anchors=tuple(anchors)))
    return tuple(out)
