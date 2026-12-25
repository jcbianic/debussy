"""plan: the Plan brick over HTTP. Each route calls `Plan` and returns its view.

GET  /plan?columns=&rows=&scope=&board=   the plan at a cut (`yours`: the caller's intakes to arm) (default: horizons, no rows, all; columns `release`; rows `feature` or `board`; scope `feature:N`, one feature's view; `board` a comma-separated list of boards the plan is limited to, none: all): its columns, and the intakes still raw. Cheap: the
                                   ledger alone, the console reads it again when `/changes` says the ledger moved; 422 `CUT` for a cut it does not admit (an unknown board, boards with a feature's view)
GET  /plan/counts                  how many of its intakes wait for the caller, whatever the cut: `yours`, to arm, and `triage`, still raw; what the console's sidebar polls on every page, where the plan is some 60 KB
GET  /plan/issues?fresh=&board=    what the boards' groups offer (those of `board`, a comma-separated list, alone, when given) to triage, read on GitHub (never polled: `fresh` asks anew); `failure` says a group GitHub did not answer
POST /plan/issues                  an issue taken into the plan (`board`, `group`, `number`): a raw intake (201); 409 `NOT_IN_GROUP` when the group no longer offers it
GET  /plan/intakes/{id}/arming     the load of the board a ready intake would be armed on (`PlanArming`): asked when the Director opens the arming, the ledger alone;
                                   409 `NOT_READY`, `ARMED` or `BLOCKED`, 404 for an unknown intake
POST /plan/intakes/{id}/arm        a ready intake armed: its card is born, by Card's creation (201, the card); 409 `NOT_READY`, `ARMED`, `BLOCKED` (a blocker has not finished), 404 for an unknown intake
POST /plan/features                a feature (`title`, `destination`): 201, its view; 422 without a title. It is placed and filled by `/plan/changes`
                                   (`feature:N` placed, an intake `attached`)
POST /plan/releases               a release (`name`, `date` indicative, `AAAA-MM-JJ`): 201, its view; 422 without a name or with a wrong date. A feature is filed in it, and it is
                                   placed or delivered (the Director's, 409 `DIRECTOR` for any other, 409 `DELIVERED` twice), by `/plan/changes`
POST /plan/ideas                   an idea typed in (`title`, `brief`, `board`), a raw intake (201), no card is born; 422 `BOARD` for an unknown board
GET  /plan/addressees              the Directors an intake may be addressed to (active logins, `login` and `name`): a file outside the ledger, read when the triage opens, never polled. An intake is addressed by `/plan/changes` (`kind: addressed`; 422 `ADDRESSEE`, 409 `ARMED`)
GET  /plan/recruits                the plan's team (`recruits` of `plans/plan.toml`): each agent with its name, face, and whether a conversation runs or awaits the Director's answer
POST /plan/recruits/{agent}/conversations   {text, conversation?, new?, files?}  the Director's message to a recruit, in one of its conversations about the plan (201, `Told`;
                                   409 `NOT_RECRUIT`, `DIRECTOR` or `PAUSED`, 404 for an unknown conversation or agent)
GET  /plan/recruits/{agent}/conversations   its conversations about the plan, newest first, and `read_only` (declared | real)
POST /plan/changes                 one decision on an intake (`key`, `change`): answers `Changed`, whose `before` undoes it; 422 for a refusal, 404 for an unknown intake"""

from __future__ import annotations

from collections.abc import Callable

from fastapi import APIRouter
from pydantic import BaseModel

from debussy.board import Talks
from debussy.build import Debussy
from debussy.card import CardView
from debussy.plan import (
    Changed,
    Cut,
    FeatureView,
    IntakeView,
    NewFeature,
    NewIdea,
    NewRelease,
    PlanAddressee,
    PlanArming,
    PlanChange,
    PlanCounts,
    PlanIssues,
    PlanRecruit,
    PlanView,
    ReleaseView,
    TakeIssue,
    intake_key,
)
from debussy.session import Attachment, Told
from debussy_gateway.director import Who
from debussy_gateway.lanes import Route


class Decision(BaseModel):
    key: str
    change: PlanChange


class Say(BaseModel):
    text: str = ""
    conversation: str = ""
    new: bool = False
    files: list[Attachment] = []


def _boards(text: str) -> tuple[str, ...]:
    """The boards of `?board=a,b`, each once, in order: reading the address is the gateway's work, the plan receives a list."""
    return tuple(dict.fromkeys(b for b in (x.strip() for x in text.split(",")) if b))


def router(bricks: Callable[[], Debussy]) -> APIRouter:
    r = APIRouter(route_class=Route, prefix="/plan", tags=["plan"])

    @r.get("", response_model=PlanView)
    def get_plan(who: Who, columns: str = "horizon", rows: str = "none", scope: str = "all", board: str = "") -> PlanView:
        return bricks().plans.read(Cut(columns=columns, rows=rows, scope=scope, boards=_boards(board)), who)

    @r.get("/counts", response_model=PlanCounts)
    def get_counts(who: Who) -> PlanCounts:
        return bricks().plans.counts(who)

    @r.get("/issues", response_model=PlanIssues)
    def get_issues(fresh: bool = False, board: str = "") -> PlanIssues:
        return bricks().plans.issues(fresh, _boards(board))

    @r.post("/issues", response_model=IntakeView, status_code=201)
    def take_issue(body: TakeIssue, who: Who) -> IntakeView:
        return bricks().plans.take(body, who)

    @r.get("/intakes/{id}/arming", response_model=PlanArming)
    def get_arming(id: int) -> PlanArming:
        return bricks().plans.arming(intake_key(id))

    @r.post("/intakes/{id}/arm", response_model=CardView, status_code=201)
    def arm_intake(id: int, who: Who) -> CardView:
        return bricks().plans.arm(intake_key(id), who)

    @r.post("/ideas", response_model=IntakeView, status_code=201)
    def create_idea(body: NewIdea, who: Who) -> IntakeView:
        return bricks().plans.create(body, who)

    @r.post("/features", response_model=FeatureView, status_code=201)
    def create_feature(body: NewFeature, who: Who) -> FeatureView:
        return bricks().plans.create(body, who)

    @r.post("/releases", response_model=ReleaseView, status_code=201)
    def create_release(body: NewRelease, who: Who) -> ReleaseView:
        return bricks().plans.create(body, who)

    @r.get("/addressees", response_model=list[PlanAddressee])
    def get_addressees() -> list[PlanAddressee]:
        return bricks().plans.addressees()

    @r.get("/recruits", response_model=list[PlanRecruit])
    def get_recruits() -> list[PlanRecruit]:
        return bricks().plans.recruits()

    @r.post("/recruits/{agent}/conversations", response_model=Told, status_code=201)
    def talk_to_recruit(agent: str, body: Say, who: Who) -> Told:
        return bricks().plans.talk(agent, body.text, who, conversation=body.conversation, new=body.new, files=body.files)

    @r.get("/recruits/{agent}/conversations", response_model=Talks)
    def recruit_conversations(agent: str) -> Talks:
        return bricks().plans.talks(agent)

    @r.post("/changes", response_model=Changed)
    def change_plan(body: Decision, who: Who) -> Changed:
        return bricks().plans.set(body.key, body.change, who)

    return r
