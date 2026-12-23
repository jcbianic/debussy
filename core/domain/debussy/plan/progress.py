"""progress: what an intake says of its card, folded from what Card reads of it (`CardProgress`). Pure.

An armed intake is *working* while its card is not at an end state, *finished* when the card ended in success, *failed* when it ended in
failure, and *archived* when the card was put away without ending: that is neither finished nor working. Computed at each reading, never
kept: the plan holds the card's number and nothing of its state."""

from __future__ import annotations

from typing import Literal, Protocol

from debussy.plan.views import FeatureProgress, IntakeProgress, IntakeView


class CardRead(Protocol):
    """What the plan asks of a `CardProgress` (Card's view, which its interface does not export): these fields, read."""

    id: int
    state: str
    state_label: str
    column: str
    word: str
    outcome: str
    archived: bool
    sub_done: int
    sub_failed: int
    sub_total: int


def phase(p: CardRead) -> Literal["working", "finished", "failed", "archived"]:
    """`finished`, `failed`, `archived` or `working`: an end state wins over the archive, which only says a card not ended was put away."""
    if p.outcome == "success":
        return "finished"
    if p.outcome == "failure":
        return "failed"
    return "archived" if p.archived else "working"


def of(p: CardRead) -> IntakeProgress:
    return IntakeProgress(
        card=p.id, phase=phase(p), state=p.state, state_label=p.state_label, column=p.column, word=p.word,
        sub_done=p.sub_done, sub_failed=p.sub_failed, sub_total=p.sub_total,
    )  # fmt: skip


def of_feature(intakes: list[IntakeView]) -> FeatureProgress:
    """A feature's progress over its intakes still alive, one count each: sub-cards of a split card are never counted (they are the card's)."""
    phases = [v.progress.phase if v.progress else ("working" if v.card is not None else "") for v in intakes]
    return FeatureProgress(
        total=len(phases), done=phases.count("finished"), failed=phases.count("failed"), working=phases.count("working"),
        to_arm=phases.count(""),
    )  # fmt: skip


def release_state(delivered: bool, p: FeatureProgress, had_intakes: bool) -> Literal["open", "ready", "delivered", "reopened"]:
    """A release is *ready* when it has had an intake (`had_intakes`, the dropped and merged ones count) and every one still alive is finished;
    *delivered* once the Director said so, *reopened* when it was and an intake is no longer finished (a card reopened): said by reading,
    nothing is rewritten."""
    whole = had_intakes and p.done == p.total
    if delivered:
        return "delivered" if p.done == p.total else "reopened"
    return "ready" if whole else "open"
