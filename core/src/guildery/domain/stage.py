"""stage: where a console card stands, which verdicts it takes, and where a verdict leads.

Pure rules, no I/O, no clock (the caller passes `now`). One state machine for the two kinds of card
of the console's board: a Guildery improvement proposal (context "") and a card of a production
context such as a production context (context "<id>", its workflow from contexts/<id>.json). The caller fills a
CardFacts from its files and GitHub; nothing here reads them.

A card is at one Stage (the v1 console's `stage`, with `building` split in two: BUILDING is a running
session, GO_SENT every other building case; v1 building = GO_SENT + BUILDING; plus DELIVERING and
REJECTED, which only a production-context PR gives). Its Step is that stage seen through a
workflow (step_of). Rules:

- an orchestrated card of a production context takes its stage from its PR (branch <id> or <id>-..., the latest):
  open = DELIVERING, merged = DELIVERED, closed = REJECTED; a card the Director closed stays CLOSED;
- « À valider » (kind ux, session done, before/after pair to look at): VALIDATE. A Go there is not a
  go: the v1 answer is `validate` (it writes land.valid); « Ajuster » (reframe) is `refuse`;
- GO_SENT, BUILDING and DELIVERING are already decided: only close is taken (the v1 console's
  gateway guard, which the v1 itself lets through);
- DROPPED (not framed yet) takes close only; DELIVERED, CLOSED and REJECTED take nothing;
- with improvement paused (operating/NO_IMPROVE; it concerns the Guildery board's cards only) go, reframe and the validation answers are refused;
- an orchestrated card (mode "orchestrated": one session, card-<id>, talks to the Director through the card's journal,
  guildery.domain.card_log) takes its stage from `_orchestrated_stage`, from the journal's facts (answer, awaiting,
  validating, ready) and its orchestrator's run;
- any other card (mode "archived", the default: no journal, an old classic card) is shown read-only, `_archived_stage`:
  close = CLOSED; delivered (card.delivered, or the old land.ok; for a production context, its PR merged) = DELIVERED; a retro, production or ux proposal
  framed, unanswered, inside RETRO_TTL = FRAMED, which takes a Go (it arms a card) or a close; everything else CLOSED.
  An archived card is never built, validated or landed: it takes none of the live stages.

Public interface: Verdict, Refused, stage_of, step_of, latest_pr, allowed_verdicts, next, v1_answer.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import StrEnum

RETRO_TTL_DAYS = 7   # a retro, production or ux proposal unanswered this long expires
AUTO_SOURCES = ("retro", "production", "ux")   # the proposals the Guildery makes itself: only they can still be armed


class Stage(StrEnum):
    DROPPED = "dropped"      # idea dropped, AIOps has not framed it yet
    FRAMED = "framed"        # framed, waits for the Director's verdict
    VALIDATE = "validate"    # kind ux applied, waits for the Director's look at its before/after
    GO_SENT = "go-sent"      # Go given, no session running (waiting, queued, failed, not landed yet)
    BUILDING = "building"    # a session is running
    DELIVERING = "delivering"   # production context: its PR to the delivery base is open
    DELIVERED = "delivered"     # delivered (self) or its PR merged (production context)
    CLOSED = "closed"        # closed by the Director, or expired without a Go
    REJECTED = "rejected"    # production context: its PR closed without merge


class Verdict(StrEnum):
    GO = "go"
    LATER = "later"
    REFRAME = "reframe"   # « Ajuster »
    CLOSE = "close"       # « Rejeter »


@dataclass(frozen=True)
class Refused:
    reason: str
    kind: str = "conflict"   # "invalid" (a missing note, a missing proof) or "conflict" (the card's state forbids it)


@dataclass(frozen=True)
class Step:
    id: str
    label: str


SELF_WORKFLOW = (Step("framing", "Cadrage"), Step("awaiting-verdict", "Attente du verdict"), Step("go-sent", "Go transmis"),
                 Step("building", "Construction"), Step("validation", "À valider"), Step("delivered", "Livrée"), Step("closed", "Fermée"))


@dataclass(frozen=True)
class RunFacts:
    """The latest session of an orchestrated card (card-<id>)."""
    status: str                       # running, done, failed, lost, stopped
    started_at: datetime | None = None
    ended_at: datetime | None = None
    id: str = ""                      # its run id (runtime/sessions/<id>.json)


@dataclass(frozen=True)
class UxFacts:
    """What a kind ux card whose session is done shows (bin/console ux_gate)."""
    proof: bool = False               # bridge/review/improve-<id>.md is there
    patch: str = ""                   # patch id of its branch against main; "" = no branch or no change
    validated_patch: str = ""         # what runtime/land.valid/improve-<id> holds (its presence is the validation; the id is a record)
    pairs: int = 0                    # before/after pairs delivered


@dataclass(frozen=True)
class PrFacts:
    head: str                         # head branch
    state: str                        # open, merged, closed
    at: datetime


@dataclass(frozen=True)
class CardFacts:
    id: str
    now: datetime
    context: str = ""                 # "" = the Guildery itself
    framed: bool = False              # a framing exists
    kind: str = ""                    # the framing's kind (ux...)
    source: str = ""                  # the framing's source (retro, production, ux, instance...)
    framed_week_end: datetime | None = None   # end of the framing's week (expiry)
    answer: str | None = None         # the Director's latest answer: go, later, reframe, close
    answer_at: datetime | None = None
    landed: bool = False              # bin/land landed its branch
    ux: UxFacts = field(default_factory=UxFacts)
    prs: tuple[PrFacts, ...] = ()     # the context's PRs
    paused: bool = False              # operating/NO_IMPROVE exists and this card's board is the Guildery's (a doubtful context is)
    mode: str = "archived"            # "orchestrated": run by one session through the card's journal (the facts below apply); "archived": read-only
    awaiting: str = ""                # orchestrated: "director" while the journal holds an open question, verdict or validation
    validating: bool = False          # orchestrated: the open request is a validation of the delivered change
    ready: bool = False               # orchestrated: the orchestrator declared the change ready (the tick lands it)
    orchestrator: RunFacts | None = None   # orchestrated: the latest session card-<id>
    children: int = 0                 # orchestrated: the child cards a split gave it (a mother card has no Go: it follows them)
    children_done: int = 0            # ... of which landed or closed


def _matches(head: str, task: str) -> bool:
    return head == task or head.startswith(task + "-")


def _orchestrated_stage(f: CardFacts) -> Stage:
    """The stage of an orchestrated card. Its Go comes from the journal only (f.answer); alive = its orchestrator runs."""
    alive = f.orchestrator is not None and f.orchestrator.status == "running"
    if f.answer == "close":
        return Stage.CLOSED
    if f.landed:
        return Stage.DELIVERED
    if f.children and f.children_done < f.children:
        return Stage.BUILDING  # a mother card: its children are open, it takes close only
    if f.children and f.awaiting == "director" and f.validating:
        return Stage.VALIDATE  # all its children are delivered or closed: the Director validates
    if not f.framed:
        return Stage.DROPPED   # being framed, or the orchestrator died before: no verdict to take either way
    if f.answer != "go":
        return Stage.FRAMED    # awaiting the verdict, a reframe or « plus tard »
    if f.ready:
        return Stage.GO_SENT   # the tick lands it (bin/land)
    if f.awaiting == "director" and f.validating:
        return Stage.VALIDATE
    return Stage.BUILDING if alive else Stage.GO_SENT   # not alive: stalled, nothing runs it


def latest_pr(f: CardFacts) -> PrFacts | None:
    """The context's latest PR of the card (branch <id> or <id>-...) that is open, merged or closed; None without one."""
    prs = [p for p in f.prs if _matches(p.head, f.id) and p.state in _PR_STAGE]
    return max(prs, key=lambda p: p.at) if prs else None


def _archived_stage(f: CardFacts) -> Stage:
    """The stage of a card without a journal: what it ended as, or the one proposal a Go can still arm."""
    if f.answer == "close":
        return Stage.CLOSED
    if f.context:
        pr = latest_pr(f)
        return Stage.DELIVERED if pr and pr.state == "merged" else Stage.CLOSED
    if f.landed:
        return Stage.DELIVERED
    if (f.framed and f.source in AUTO_SOURCES and f.answer is None
            and not (f.framed_week_end and f.framed_week_end < f.now - timedelta(days=RETRO_TTL_DAYS))):
        return Stage.FRAMED
    return Stage.CLOSED


def _own_stage(f: CardFacts) -> Stage:
    return _orchestrated_stage(f) if f.mode == "orchestrated" else _archived_stage(f)


_PR_STAGE = {"open": Stage.DELIVERING, "merged": Stage.DELIVERED, "closed": Stage.REJECTED}


def stage_of(f: CardFacts) -> Stage:
    """The card's stage. An orchestrated card of a production context with a PR (branch <id> or <id>-..., the latest) takes the PR's, unless closed."""
    stage = _own_stage(f)
    if f.mode == "orchestrated" and f.context and stage is not Stage.CLOSED and (pr := latest_pr(f)):
        return _PR_STAGE[pr.state]
    return stage


_STEP_IDS = {
    Stage.DROPPED: ("framing",), Stage.FRAMED: ("awaiting-verdict",), Stage.VALIDATE: ("validation", "awaiting-verdict"),
    Stage.GO_SENT: ("go-sent", "building"), Stage.BUILDING: ("building",), Stage.DELIVERING: ("delivering", "landing", "review"),   # "landing": the old id, still in an instance's context file
    Stage.DELIVERED: ("delivered",), Stage.CLOSED: ("closed", "rejected"), Stage.REJECTED: ("rejected", "closed"),
}


def step_of(stage: Stage, workflow: tuple[Step, ...] = SELF_WORKFLOW) -> Step:
    """The workflow's step for a stage: the first of its candidates the workflow has (go-sent else building; landing else review;
    closed else rejected). ValueError when the workflow has none."""
    by_id = {s.id: s for s in workflow}
    for sid in _STEP_IDS[stage]:
        if sid in by_id:
            return by_id[sid]
    raise ValueError(f"workflow has no step for stage {stage.value}")


def next(f: CardFacts, verdict: Verdict, note: str = "") -> Stage | Refused:
    """The stage after the Director's verdict, or why it is refused. A Go on a VALIDATE card is its validation; a reframe there
    is the refusal: both lead to GO_SENT (the tick lands a validated card, the governor resumes a refused one)."""
    stage = stage_of(f)
    if stage in (Stage.DELIVERED, Stage.CLOSED, Stage.REJECTED):
        return Refused("déjà livrée ou fermée")
    if verdict is Verdict.CLOSE:
        return Stage.CLOSED
    if stage in (Stage.GO_SENT, Stage.BUILDING, Stage.DELIVERING):
        return Refused("déjà tranchée : le Go est transmis, la carte est en construction")
    if stage is Stage.DROPPED:
        return Refused("pas encore cadrée : AIOps la cadre d'abord")
    if f.mode != "orchestrated" and verdict in (Verdict.LATER, Verdict.REFRAME):
        return Refused("carte archivée : un Go arme une carte neuve, rien d'autre n'a plus lieu")
    if verdict is Verdict.LATER:
        return stage
    if f.paused:
        return Refused("auto-amélioration en pause (operating/NO_IMPROVE)")
    if verdict is Verdict.REFRAME:
        if not note.strip():
            return Refused("une note est requise pour recadrer" if stage is Stage.FRAMED
                           else "une note est requise pour refuser : ce qui ne va pas, pour sa session", "invalid")
        return stage if stage is Stage.FRAMED else Stage.GO_SENT
    if stage is Stage.VALIDATE and f.kind == "ux" and not f.children:   # Go (a process or mother card has no before/after to look at)
        if not f.ux.pairs:
            return Refused("pas de paire avant/après déposée : refuse-la pour la renvoyer à sa session", "invalid")
        if not f.ux.patch:
            return Refused("sa branche est introuvable ou vide")
    return Stage.GO_SENT


def allowed_verdicts(f: CardFacts) -> set[Verdict]:
    """The verdicts the card takes now (a note is assumed for those that need one)."""
    return {v for v in Verdict if not isinstance(next(f, v, "x"), Refused)}


def v1_answer(f: CardFacts, verdict: Verdict) -> str:
    """The v1 console's answer (/api/proposal) a verdict is sent as: go, later, reframe, close; on a VALIDATE card a Go is
    `validate` (writes land.valid, no message) and a reframe is `refuse`."""
    if stage_of(f) is Stage.VALIDATE:
        return {Verdict.GO: "validate", Verdict.REFRAME: "refuse"}.get(verdict, verdict.value)
    return verdict.value
