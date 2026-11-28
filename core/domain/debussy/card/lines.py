"""lines: what `Cards.write` is asked, a line of a card's journal, one type per kind (`views.Writes`). Pure.

    Write(kind="question", text="…")            a line of a kind the card's type declares; `to`, the line it answers
    Decide(decision="framing", option="go")     the Director's decision, one its board declares; `ask`, a demand with it
    Ask(required=["shots"])                     what the Director asks for a step ahead of the card
    Progress(text="Plan validé")                where the card is, the core's kind `progress`
    Branch(head="fix/x")                        the head and the base its diff is read on in a repository

What a line says of itself is held here, before the ledger is read: `permitted(line, caller)`, who may write it (`DIRECTORS`, the
one table: a decision and a demand are the Director's alone, refused before the caller's own card is asked), and `checked(line)`,
the line as it is kept (a text trimmed and bounded, a branch's exact names). So are the words a line is written and told in
(`demand_text`, `decision_told`, `demand_told`): the service reads what they are made of and hands it over. What depends on the card
(its board declares the kind, the decision, the step, the repository) is the service's, in its transaction."""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from debussy.card.model import LINE_MAX, checked_progress, checked_ref
from debussy.card.views import Ask, Branch, Decide, Progress, Write, Writes
from debussy.kernel.caller import Caller
from debussy.kernel.errors import invalid, refused

DIRECTORS: Mapping[type, str] = {  # the kinds only the Director writes, and what a session that tries is told
    Decide: "une décision est prise par le Directeur seul : une session la demande",
    Ask: "une demande d'artefacts se pose par le Directeur seul",
}


def permitted(line: Writes[object], caller: Caller) -> None:
    """A decision and a demand are the Director's: a session is refused, its own card's included (ADR 0065, D6)."""
    if (why := DIRECTORS.get(type(line))) and caller.kind != "director":
        raise refused("DIRECTOR_ONLY", why)


def checked[L: Writes[object]](line: L) -> L:
    """The line with its values as they are kept, or INVALID: a text trimmed and bounded, a branch's names exact and apart."""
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


def demand_text(step: str, required: Sequence[str], optional: Sequence[str], labels: Mapping[str, str], briefs: Sequence[str]) -> str:
    """What a demand's line says: the step it aims at (its label), each type of artifact asked in the board's words, required or
    optional, then the brief of each."""
    words = [f"« {labels[a]} » (obligatoire)" for a in required] + [f"« {labels[a]} » (facultatif)" for a in optional]
    return "\n".join([f"pour « {step} » : {', '.join(words)}", *briefs])


def demand_told(text: str) -> str:
    """What the card's handler is told of a demand: its line."""
    return f"Demande, {text}."


def decision_told(taken: str, green: bool, note: str, asked: str = "") -> str:
    """What the card's handler is told of a decision: the decision and its option in words, whether it is green, its note, and the
    demand written with it (`asked`, its line; empty: none)."""
    text = f"Décision, {taken}" + (" (verte)" if green else "") + "."
    text += f"\nNote : {note}" if note else ""
    return text + (f"\n{demand_told(asked)}" if asked else "")
