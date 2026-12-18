"""updating: the update the Director asked for, and where it stands (card 567). The click writes the request in `<runtime>/UPDATING`
(`Request`: the version asked, when, how many other gestures it carries, how the last publication stood, and the cycle the alignment
asked); `progress`, pure, composes from it, the publication's outcome and the cycle's phase the one `Updating` the console shows.

    ask(runtime, target, at, others, outcome)   the request written (an earlier one is overwritten)
    fail(runtime, why)                          the request's failure kept, when the follow-up raised and no outcome or cycle will say it
    stamp(runtime, cycle)                       the cycle the alignment asked, kept on the request (when it names the version asked)
    read(runtime)                               the request, or None
    progress(asked, outcome, phase, running, taker)   the `Updating` to show, or None

What it compares is what it saw at the click or kept since, by equality: the outcome's `at` and the cycle's `asked_at` come from two
clocks, which are never set against each other."""

from __future__ import annotations

from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ValidationError

from debussy.instance.draft import Outcome
from debussy.kernel.views import View
from debussy.runtime import Phase

UPDATING = "UPDATING"  # in the runtime's folder: the update the Director asked, and what was seen at the click

Step = Literal["asked", "publishing", "aligning", "preparing", "ready", "switching", "done"]
Reason = Literal["", "conflict", "failed", "align_refused", "cycle"]


class Request(BaseModel):
    target: str
    asked_at: str
    others: int = 0  # the other gestures the publication carries
    outcome: Outcome | None = None  # how the last publication stood at the click: only a different one is news
    cycle: str = ""  # `asked_at` of the cycle the alignment asked for this version; empty until then
    failed: str = ""  # why the follow-up stopped (it raised where nothing else is kept); empty until then


class Updating(View):
    """Where the update asked stands: its `step`; `reason` when it did not get through (`why` in words); `held` when it is under way and
    nothing takes it up (the `debussy start` is gone)."""

    step: Step
    target: str = ""
    running: str = ""
    asked_at: str = ""
    pr: str = ""  # the pull request's number (the last segment of `url`)
    url: str = ""
    others: int = 0
    reason: Reason = ""
    why: str = ""
    held: bool = False


def ask(runtime: Path, target: str, at: str, others: int, outcome: Outcome | None) -> None:
    runtime.mkdir(parents=True, exist_ok=True)
    (runtime / UPDATING).write_text(Request(target=target, asked_at=at, others=others, outcome=outcome).model_dump_json())


def read(runtime: Path) -> Request | None:
    try:
        return Request.model_validate_json((runtime / UPDATING).read_text())
    except OSError, ValidationError:
        return None


def stamp(runtime: Path, cycle: str, target: str | None) -> None:
    """The cycle the alignment asked kept on the request, when the request is for `target`."""
    if (asked := read(runtime)) is not None and asked.target == target and cycle:
        (runtime / UPDATING).write_text(asked.model_copy(update={"cycle": cycle}).model_dump_json())


def fail(runtime: Path, why: str) -> None:
    """The request ended by a failure nothing else records: it is no longer « under way » for ever."""
    if (asked := read(runtime)) is not None and not asked.failed:
        (runtime / UPDATING).write_text(asked.model_copy(update={"failed": why}).model_dump_json())


def _pr(url: str) -> str:
    return url.rstrip("/").rpartition("/")[2] if url else ""


def _cycle(phase: Phase, running: str, taker: bool, asked: Request | None) -> Updating:
    target = asked.target if asked else phase.target
    step: Step
    reason: Reason = ""
    why = ""
    if phase.state == "asked":
        step = "preparing"
    elif phase.state == "going":
        step = "ready" if phase.stage == "ready" else "switching" if phase.stage == "switching" else "preparing"
        if phase.why:
            reason, why = "cycle", phase.why
    elif phase.state == "failed":
        step, reason, why = "preparing", "cycle", phase.why
    elif not target or running == target:
        step = "done"
    else:
        step, reason, why = "preparing", "cycle", phase.why
    return Updating(
        step=step,
        target=target,
        running=running,
        asked_at=asked.asked_at if asked else phase.asked_at,
        others=asked.others if asked else 0,
        reason=reason,
        why=why,
        held=not taker and not reason and step != "done",
    )


def progress(asked: Request | None, outcome: Outcome | None, phase: Phase, running: str, taker: bool) -> Updating | None:
    if asked is None or running == asked.target:  # nothing asked from here, or reached: the cycle alone says it
        return _cycle(phase, running, taker, None) if phase.kind == "update" else None
    if asked.failed:  # the follow-up raised (after the merge): the cycle failed, the old code still runs
        return Updating(
            step="preparing",
            target=asked.target,
            running=running,
            asked_at=asked.asked_at,
            others=asked.others,
            reason="cycle",
            why=asked.failed,
        )
    if asked.cycle:  # the alignment asked our cycle
        if phase.kind == "update" and phase.asked_at == asked.cycle:
            return _cycle(phase, running, taker, asked)
        # a newer cycle overwrote it before the target
        return Updating(
            step="preparing", target=asked.target, running=running, asked_at=asked.asked_at, others=asked.others, reason="cycle"
        )
    new = outcome if outcome != asked.outcome else None
    step: Step = "asked"
    reason: Reason = ""
    why, url = "", ""
    if new is not None:
        url = new.url
        match new.state:
            case "publishing":
                step = "publishing"
            case "conflict" | "failed":
                step, reason, why = "publishing", new.state, new.why
            case "align_refused":
                step, reason, why = "aligning", "align_refused", new.why
            case "published":
                step = "aligning"
    return Updating(
        step=step,
        target=asked.target,
        running=running,
        asked_at=asked.asked_at,
        pr=_pr(url),
        url=url,
        others=asked.others,
        reason=reason,
        why=why,
        held=not taker and not reason,
    )
