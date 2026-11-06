"""stage: where a console card stands, which verdicts it takes, and where a verdict leads.

Pure rules, no I/O, no clock (the caller passes `now`). One state machine for the two kinds of card
of the console's board: a Guildery improvement proposal (context "") and a card of a production
context such as Tempo (context "<id>", its workflow from contexts/<id>.json). The caller fills a
CardFacts from its files and GitHub; nothing here reads them.

A card is at one Stage (the v1 console's `stage`, with `building` split in two: BUILDING is a running
session, GO_SENT every other building case; v1 building = GO_SENT + BUILDING; plus LANDING and
REJECTED, which only a production-context PR gives). Its Step is that stage seen through a
workflow (step_of). Rules:

- a card of a production context takes its stage from its PR (branch <id> or <id>-..., the latest):
  open = LANDING, merged = LANDED, closed = REJECTED; a card the Director closed stays CLOSED;
- « À valider » (kind ux, session done, before/after pair to look at): VALIDATE. A Go there is not a
  go: the v1 answer is `validate` (it writes land.valid); « Ajuster » (reframe) is `refuse`;
- GO_SENT, BUILDING and LANDING are already decided: only close is taken (the v1 console's
  gateway guard, which the v1 itself lets through);
- DROPPED (not framed yet) takes close only; LANDED, CLOSED and REJECTED take nothing;
- with improvement paused (operating/NO_IMPROVE) go, reframe and the validation answers are refused;
- an orchestrated card (mode "orchestrated": one session, card-<id>, talks to the Director through the card's journal,
  guildery.domain.card_log) takes its stage from `_orchestrated_stage`, from the journal's facts (answer, awaiting,
  validating, ready) and its orchestrator's run; a classic card ignores those facts;
- a « méta » card (an orchestrated card with children, split from it by its orchestrator) has no Go: it is BUILDING while its
  children are carried out (even not framed), VALIDATE when it asks the Director to close it (his Go is then the v1 answer
  `validate`), LANDED once validated; only a close is taken while it builds.

Public interface: Verdict, Refused, stage_of, step_of, allowed_verdicts, next, v1_answer.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import StrEnum

RETRO_TTL_DAYS = 7   # a retro or production proposal unanswered (or « pas maintenant ») this long expires


class Stage(StrEnum):
    DROPPED = "dropped"      # idea dropped, AIOps has not framed it yet
    FRAMED = "framed"        # framed, waits for the Director's verdict
    VALIDATE = "validate"    # kind ux applied, waits for the Director's look at its before/after
    GO_SENT = "go-sent"      # Go given, no session running (waiting, queued, failed, not landed yet)
    BUILDING = "building"    # a session is running
    LANDING = "landing"      # production context: its PR to the delivery base is open
    LANDED = "landed"        # landed (self) or its PR merged (production context)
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
    """The latest session of the card (improve-<id>, or its build-<issue>)."""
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
    run: RunFacts | None = None
    queued: bool = False              # refused for a full pool, in runtime/improve-queue
    landed: bool = False              # bin/land landed its branch
    ux: UxFacts = field(default_factory=UxFacts)
    prs: tuple[PrFacts, ...] = ()     # the context's PRs
    paused: bool = False              # operating/NO_IMPROVE exists
    scope: bool = False               # a context card's builder stopped on AWAITING-VERDICT: its scope waits for the Director
    mode: str = "classic"             # "orchestrated": run by one session through the card's journal (the facts below apply)
    awaiting: str = ""                # orchestrated: "director" while the journal holds an open question, verdict or validation
    validating: bool = False          # orchestrated: the open request is a validation of the delivered change
    ready: bool = False               # orchestrated: the orchestrator declared the change ready (the tick lands it)
    orchestrator: RunFacts | None = None   # orchestrated: the latest session card-<id>
    children: int = 0                 # orchestrated: how many child cards it was split into (non-zero = a « méta » card)
    children_done: int = 0            # orchestrated: how many of them are closed or landed
    delivered: bool = False           # orchestrated: a mother whose end the Director validated


def _matches(head: str, task: str) -> bool:
    return head == task or head.startswith(task + "-")


def _ux_gate(f: CardFacts, run: RunFacts) -> Stage:
    asked, ended = f.answer_at, run.ended_at or run.started_at
    if f.answer == "refuse" and asked and ended and asked > ended:
        return Stage.GO_SENT   # refused: the governor sends it back to its session
    if not f.ux.proof or not f.ux.patch:
        return Stage.GO_SENT   # proof not deposited, or not in main yet: the governor checks
    return Stage.GO_SENT if f.ux.validated_patch else Stage.VALIDATE   # validated (whatever a rebase or a fix changed since): the tick lands it


def _orchestrated_stage(f: CardFacts) -> Stage:
    """The stage of an orchestrated card. Its Go comes from the journal only (f.answer); alive = its orchestrator runs."""
    alive = f.orchestrator is not None and f.orchestrator.status == "running"
    if f.answer == "close":
        return Stage.CLOSED
    if f.children:   # a mother: carried out by its children, no Go, no framing of its own
        if f.delivered:
            return Stage.LANDED
        return Stage.VALIDATE if f.awaiting == "director" and f.validating else Stage.BUILDING
    if f.landed:
        return Stage.LANDED
    if not f.framed:
        return Stage.DROPPED   # being framed, or the orchestrator died before: no verdict to take either way
    if f.answer != "go":
        return Stage.FRAMED    # awaiting the verdict, a reframe or « plus tard »
    if f.ready:
        return Stage.GO_SENT   # the tick lands it (bin/land)
    if f.awaiting == "director" and f.validating:
        return Stage.VALIDATE
    return Stage.BUILDING if alive else Stage.GO_SENT   # not alive: stalled, nothing runs it


def _own_stage(f: CardFacts) -> Stage:
    if f.mode == "orchestrated":
        return _orchestrated_stage(f)
    run, now = f.run, f.now
    if run and f.answer == "go" and (f.answer_at or now) > (run.started_at or now):
        run = None   # a new Go since that run: the governor applies it again
    if f.answer == "close":
        return Stage.CLOSED
    if run and run.status == "running":
        return Stage.BUILDING
    if f.queued:
        return Stage.GO_SENT
    if run and run.status == "done":
        if f.context and f.scope:
            return Stage.VALIDATE   # the builder wrote its scope and stopped: « À valider », the Director's go / changes / reject
        if f.context:
            return Stage.GO_SENT   # a context card is never landed by bin/land: only its PR moves it
        if f.landed:
            return Stage.LANDED
        return _ux_gate(f, run) if f.kind == "ux" else Stage.GO_SENT
    if run or f.answer == "go":
        return Stage.GO_SENT
    if not f.framed:
        return Stage.DROPPED
    if (f.source in ("retro", "production") and f.answer in (None, "later") and f.framed_week_end
            and f.framed_week_end < now - timedelta(days=RETRO_TTL_DAYS)):
        return Stage.CLOSED
    return Stage.FRAMED


_PR_STAGE = {"open": Stage.LANDING, "merged": Stage.LANDED, "closed": Stage.REJECTED}


def stage_of(f: CardFacts) -> Stage:
    """The card's stage. A card of a production context with a PR (branch <id> or <id>-..., the latest) takes the PR's, unless closed."""
    stage = _own_stage(f)
    if f.context and stage is not Stage.CLOSED:
        prs = [p for p in f.prs if _matches(p.head, f.id) and p.state in _PR_STAGE]
        if prs:
            return _PR_STAGE[max(prs, key=lambda p: p.at).state]
    return stage


_STEP_IDS = {
    Stage.DROPPED: ("framing",), Stage.FRAMED: ("awaiting-verdict",), Stage.VALIDATE: ("validation", "awaiting-verdict"),
    Stage.GO_SENT: ("go-sent", "building"), Stage.BUILDING: ("building",), Stage.LANDING: ("landing", "review"),
    Stage.LANDED: ("delivered",), Stage.CLOSED: ("closed", "rejected"), Stage.REJECTED: ("rejected", "closed"),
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
    if stage in (Stage.LANDED, Stage.CLOSED, Stage.REJECTED):
        return Refused("déjà livrée ou fermée")
    if verdict is Verdict.CLOSE:
        return Stage.CLOSED
    if f.children and stage is Stage.BUILDING:
        return Refused("carte méta : chaque fille attend son Go")
    if stage in (Stage.GO_SENT, Stage.BUILDING, Stage.LANDING):
        return Refused("déjà tranchée : le Go est transmis, la carte est en construction")
    if stage is Stage.DROPPED:
        return Refused("pas encore cadrée : AIOps la cadre d'abord")
    if verdict is Verdict.LATER:
        return stage
    if stage is Stage.VALIDATE and f.scope:   # a scope: Go approves it, a reframe asks for changes (with its note), close rejects it; NO_IMPROVE concerns the Guildery's own board
        if verdict is Verdict.REFRAME and not note.strip():
            return Refused("une note est requise pour demander des changements : ce que le périmètre doit corriger", "invalid")
        return Stage.GO_SENT
    if f.paused:
        return Refused("auto-amélioration en pause (operating/NO_IMPROVE)")
    if verdict is Verdict.REFRAME:
        if f.children:
            return Refused("carte méta : rien à refuser, ferme-la ou valide-la")
        if not note.strip():
            return Refused("une note est requise pour recadrer" if stage is Stage.FRAMED
                           else "une note est requise pour refuser : ce qui ne va pas, pour sa session", "invalid")
        return stage if stage is Stage.FRAMED else Stage.GO_SENT
    if stage is Stage.VALIDATE and not (f.mode == "orchestrated" and f.kind != "ux"):   # Go (a process card has no before/after to look at)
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
