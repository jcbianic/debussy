"""views: the requests and the views of the Card brick, as pydantic models: what crosses its interface. The CLI prints them, the
gateway serves them as JSON, the console reads them through the types generated from the gateway's OpenAPI. A malformed request is a
`pydantic.ValidationError` (the edges make it exit 2, HTTP 422), before the brick is reached."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from debussy.agent import Tuned, Tuning
from debussy.artifact import ArtifactView, Mark, ProofView, Zone
from debussy.card import stats as st
from debussy.card import timeline as tl
from debussy.card.measure import Metric, Tracked
from debussy.card.model import CardEntry, Part, brief_files, clipped, issue_ref, issue_url, pull_url, running
from debussy.cycle import (
    USUAL_MIN,
    ActivityWord,
    CardTypeView,
    DecisionView,
    DemandedView,
    Gap,
    GateView,
    HeldView,
    JournalKindView,
    MoveView,
    PieceView,
    RetypeView,
    StepView,
    WaitingView,
)
from debussy.git import Issue
from debussy.journal import Entry, FileRef
from debussy.kernel.caller import key, shown
from debussy.kernel.views import UsualRangeView, View
from debussy.session import Attachment, SessionView


class IssueGroupView(View):
    """An issue group of a board, as its ledger keeps it: its filters (`state`: open, closed, all; `assignee`: a login or @me, empty:
    anyone; `milestone`: a title, empty: any), and those filters in words (`criteria`). Built by Board, which keeps the groups."""

    id: str
    label: str
    state: str = "open"
    assignee: str = ""
    milestone: str = ""
    status: str = ""
    criteria: str = ""
    repository: str = ""  # the id of the repository it reads, the default one's when the group names none (`repositories`: the board's)
    connected: bool = False  # it reads a connected repository, not the default one
    kind: str = "issues"  # `issues`, or `pulls`: the open pull requests that carry all its `labels` (card 442)
    labels: list[str] = []


class Writes[R]:
    """A line `Cards.write` writes to a card's journal, and what writing it answers with (`R`). Each kind of line is a request of
    its own (`Write`, `Decide`, `Ask`, `Progress`, `Branch`; `lines.Measure`; `Comment`, `ReviewComment` and `Answer`, and a send of several of each:
    `Comments`, `Review`, `Answers`) and says so by deriving from this. It carries nothing: a mark the types
    read (`write(key, Decide(…))` answers a `Decided`), and the list the ownership rule's test walks."""


class Born[R]:
    """The birth of a card `Cards.create` is asked, and what it answers with (`R`). Each way of being born is a request of its own
    (`NewCard`, `Arm`, `NewRequest`; `births.Learn`, `births.RoutineRun`) and says so by deriving from this. A mark the types read, as
    `Writes` is, and apart from it: a birth is free to any caller, a line is its own card's (the ownership rule's test walks `Writes`)."""


class Ask(BaseModel, Writes["Written"]):
    """What the Director asks for a step of a card, artifacts each required (the board keeps the card out of the step until they are
    deposited after the demand) or optional (asked and shown, never in the way): the step it aims at (`to`, a state ahead of the card
    on its type's path; default: the next one), and the types of artifact its card type declares. A wish (`anytime`, ADR 0044 D1 bis)
    is a demand with no step: optional types, any the card type declares, wherever the card is, in the way of no gate; `note` says in a
    line what the Director expects."""

    to: str = ""
    required: list[str] = []
    optional: list[str] = []
    anytime: bool = False
    note: str = Field(default="", max_length=280)


class NewCard(BaseModel, Born["CardView"]):
    """What a card is created with. Its board and its type there are fixed then, and a card on a board is born in its first state; on
    no board, its state may be given (a word), or left for later, and it has no type."""

    title: str = ""  # empty: the card is titled with the first line of its brief, provisionally (a title or a brief is required)
    brief: str = ""  # what is asked, in free text
    board: str = ""  # the board it sits on, by id: it must exist
    state: str = ""  # its first state, a word; on a board, its first state (the default)
    type: str = ""  # its card type, one its board declares; default: the board's first
    ask: Ask | None = None  # what the Director asks for the next step, written right after its birth (the Director alone)
    files: list[Attachment] = []  # kept with the brief and told to its handler at their paths (ADR 0080); Session's bounds, per text
    tuning: Tuning | None = (
        None  # the harness, the model and the effort its handler's agent works with, for this card (ADR 0115); only a type that exposes it takes one
    )
    director: str = ""  # the login the card is born in the name of (card 424); empty: the caller's rule; a session may not fix it


class NewRequest(BaseModel, Born["Requested"]):
    """A request for an evolution (ADR 0101): its text, which becomes the brief of a card of the instance's own board, the files kept with
    it, and where it was asked from, a key: `board:<id>`, `agent:<id>`, `card:<n>` or `instance`."""

    text: str = ""
    files: list[Attachment] = []  # kept with the brief and told to its handler at their paths (ADR 0080)
    asked_from: str = "instance"


class SubCard(BaseModel):
    """One piece of a split: its title, its brief and its card type (default: the board's first), as a new card's."""

    title: str = Field(min_length=1)
    brief: str = ""
    type: str = ""


class Split(BaseModel):
    """What a card is cut into (ADR 0069): two to twenty sub-cards, in order, born together on its board. The count is the service's to
    judge, so that its refusal says why."""

    cards: list[SubCard]


class Arm(BaseModel, Born["CardView"]):
    """A card armed from an issue: its board, one of the board's issue groups (default: its first), the issue's number in the board's
    repository, and its card type (default: the board's first). `director`: the login it is born in the name of, as a new card's."""

    model_config = ConfigDict(extra="forbid")  # a body that says an issue and a pull request is neither (`Arm | Pulled`)

    board: str = Field(min_length=1)
    group: str = ""
    issue: int = Field(ge=1)
    type: str = ""
    director: str = ""
    brief: str = ""  # written after the issue's text: what the one who arms adds (the handoffs it receives, card 424)


class Pulled(BaseModel, Born["CardView"]):
    """A card armed from a pull request that exists (card 442): its board, the pull request as typed (`42`, `#42`, `owner/name#42` or its
    address: the board's repository), and its card type (default: the board's first; a type of reprise is born further along). The card
    pushes on the head of the pull request. `director`, `brief`: as `Arm`'s, the brief written after the pull request's text."""

    model_config = ConfigDict(extra="forbid")

    board: str = Field(min_length=1)
    pull: str
    type: str = ""
    state: str = ""  # the state it is taken up at, one of its type's path that is no end (empty: the one its type is born at); card 473
    director: str = ""
    brief: str = ""


class CardView(View):
    id: int
    title: str
    brief: str = ""
    board: str = ""
    board_name: str = ""  # its board's name, what a person reads (empty on no board; its id when the board does not read)
    state: str = ""
    state_at: str = ""  # when it entered its state (empty: it has none)
    created_at: str
    updated_at: str
    requester: str = "director"
    requester_name: str = "director"
    archived_at: str | None = None  # set: archived, out of the default lists and off its board; its journal says by whom and why
    type: str = ""  # its card type on its board; empty on no board
    issue: str = ""  # the issue it was armed from, owner/name#12; empty: none
    issue_url: str = ""  # where that issue is read on GitHub
    pull: str = ""  # the pull request it takes up, owner/name#42; empty: none
    pull_url: str = ""  # where that pull request is read on GitHub
    routine: str = ""  # the routine of its board it was opened by (ADR 0041); empty: none
    parent: int = 0  # the card whose split it was born of (ADR 0069), fixed at birth; 0: none
    brief_files: list[FileRef] = []  # the files it was created with (ADR 0080), served by `Cards.attachment`
    learns: str = ""  # the agent it makes learn (ADR 0042, D8), its id; empty: none
    learns_name: str = ""  # that agent's name, what a person reads (its id when it has none)
    asked_from: str = ""  # where a request for an evolution was asked from (ADR 0101), a key; empty: not a request
    asked_from_name: str = ""  # that place's name, what a person reads (its key when it is gone)
    director: str = ""  # the login of the card's Director (ADR 0102); empty: a shared card
    theme: str = ""  # the subject of the product it moved forward (ADR 0111); empty: none
    lot: str = ""  # the lot of its board that carries it (card 568), a name; empty: none
    tuning: Tuning | None = None  # what it asked of its handler's agent at its creation (ADR 0115), the values chosen alone; None: nothing

    @classmethod
    def of(
        cls,
        c: CardEntry,
        names: Mapping[str, str],
        boards: Mapping[str, str] | None = None,
        agents: Mapping[str, str] | None = None,
        asked: Mapping[str, str] | None = None,
    ) -> CardView:
        """`names`: the names of the sessions among its parties (`Sessions.names`); `boards`: the boards' names, by id; `agents`: the agents' names, by id; `asked`: the names of the places requests were asked from, by key."""
        return cls(
            id=c.id,
            title=c.title,
            brief=c.brief,
            board=c.board,
            board_name=(boards or {}).get(c.board) or c.board,
            state=c.state,
            state_at=c.state_at,
            created_at=c.created_at,
            updated_at=c.updated_at,
            requester=key(c.requester),
            requester_name=shown(c.requester, names),
            archived_at=c.archived_at,
            type=c.type,
            issue=c.issue,
            issue_url=issue_url(c.issue),
            pull=c.pull,
            pull_url=pull_url(c.pull),
            routine=c.routine,
            parent=c.parent,
            brief_files=brief_files(c),
            learns=c.learns,
            learns_name=(agents or {}).get(c.learns) or c.learns,
            asked_from=c.asked_from,
            asked_from_name=(asked or {}).get(c.asked_from) or c.asked_from,
            director=c.director,
            theme=c.theme,
            lot=c.lot,
            tuning=Tuning.model_validate_json(c.tuning) if c.tuning else None,
        )


class Requested(View):
    """A request made: the card it is, and the session of its handler (empty while the board's capacity holds the handler back: it starts
    when a place frees)."""

    card: CardView
    session: str = ""


class DriftView(View):
    """How far the card's worktree is from the commit deposited for a server (ADR 0097): `gap` (`at`, `ahead`, `modified`, `elsewhere`:
    the one rule is the Chantier's), the commits `ahead` (none when the deposited commit is no longer in the folder's history), the files
    `modified` (not tracked ones too), the commit `deposited` and the folder's `head`, short ids."""

    gap: str
    ahead: int | None = None
    modified: int = 0
    deposited: str = ""
    head: str = ""


class RecipeRun(View):
    """What to submit to run the recipe of an artifact type (ADR 0099): its `recipe` (id), the type's `label`, the command `argv` with `{out}`
    replaced by a folder made for this run (`out`), and `cwd`, the folder it runs in."""

    recipe: str
    label: str
    argv: list[str]
    cwd: str
    out: str


class Produced(View):
    """What a recipe's job deposited (ADR 0099): the `type`, its new `version`, the `commit` Debussy read (the tree's), the `recipe`, the
    `job` (its id), how many `artifacts` the version holds, and the names `ignored`: what the recipe wrote in `{out}` and was not deposited."""

    type: str
    version: int
    commit: str
    recipe: str
    job: int
    artifacts: int
    ignored: list[str]


class ServerView(View):
    """The server of a card for an artifact of the form `server` (ADR 0097), as it is now: `name`, the type's id; `state` (`off`,
    `starting`, `up`, `failed`) and why it is off or failed (`why`, with the exit `code`); its `port` on 127.0.0.1 and its stamps;
    `tail`, the last lines of its log; what its last deposit says (`commit`, `path`, empty when none) and what its board declares (`run`,
    `cwd`); `within`, the seconds it has to answer; `drift`, the worktree against the deposit, whatever the state (it qualifies the folder,
    not the process), None when git says nothing of it."""

    name: str
    state: str
    port: int = 0
    started_at: str = ""
    up_at: str = ""
    until: str = ""
    why: str = ""
    code: int | None = None
    tail: list[str] = []
    commit: str = ""
    path: str = ""
    run: list[str] = []
    cwd: str = ""
    within: int = 60
    drift: DriftView | None = None


class MergeRun(View):
    """A pull request's merge as it ended (card 471): its `artifact` (the deposit that names it), `number` and `url`, the `outcome` (`merged`,
    `failed`, `timeout`, `unmerged`: what the forge says before the code), the command's `code` (None: it was ended at its delay), the
    `state` read from the journal after it, the end of its output (`tail`), the `seconds` it took and the `forge`'s word after it."""

    card: int
    artifact: int
    number: int
    url: str
    outcome: Literal["merged", "failed", "timeout", "unmerged"]
    code: int | None = None
    state: Literal["ready", "running", "failed", "interrupted", "merged"] = "ready"
    tail: str = ""
    seconds: float = 0.0
    forge: str = ""  # what the forge said of the pull request after the command (open, merged, closed; empty: it said nothing)


class PublishRun(View):
    """A review's publication on a pull request as it ended (card 545): its `artifact` (the deposit that names the pull request), `number` and
    `url`, the `outcome` (`published`, `failed`, `timeout`; `unpublished` for a publication the Director settled as not seen), the command's `code`
    (None: it was ended at its delay), how many comments went `lines` (on their lines) and `body` (in the review's text), the end of its output (`tail`)
    and the `seconds` it took."""

    card: int
    artifact: int
    number: int
    url: str
    outcome: Literal["published", "failed", "timeout", "unpublished"]
    code: int | None = None
    lines: int = 0
    body: int = 0
    tail: str = ""
    seconds: float = 0.0


class LiveServer(View):
    """A server that lives in the instance, with the card it serves: `card` (its number) and its `title`, `type` (the artifact type's id)
    and `label`, its `state` (`starting` or `up`), `started_at` and `until` (the end of its life)."""

    card: int
    title: str
    type: str
    label: str
    state: str
    port: int = 0
    started_at: str = ""
    until: str = ""
    why: str = ""


class ServersView(View):
    """The servers of the instance, the oldest first (ADR 0097): those that live, which count against the ceiling, or, from `halt`, those
    that were stopped."""

    servers: list[LiveServer] = []


class IssueProjectView(View):
    """An issue's place on a GitHub Project: its title, and the issue's status there (empty: none)."""

    project: str = ""
    status: str = ""


class IssueView(View):
    """An issue of a board's repository as GitHub told it when it was read: `ref` (`owner/name#12`) is what a card armed from it
    keeps."""

    ref: str
    number: int
    title: str
    url: str = ""
    body: str = ""
    state: str = "open"
    assignees: list[str] = []
    milestone: str = ""
    labels: list[str] = []
    updated_at: str = ""
    projects: list[IssueProjectView] = []

    @classmethod
    def of(cls, repository: str, i: Issue) -> IssueView:
        return cls(
            ref=issue_ref(repository, i.number),
            number=i.number,
            title=i.title,
            url=i.url,
            body=i.body,
            state=i.state,
            assignees=list(i.assignees),
            milestone=i.milestone,
            labels=list(i.labels),
            updated_at=i.updated_at,
            projects=[IssueProjectView(project=p.project, status=p.status) for p in i.projects],
        )


class ArmableIssue(View):
    """An issue of a board's group, and the card not archived armed from it (None: none yet, it may be armed)."""

    issue: IssueView
    card: int | None = None


class ArmablePull(View):
    """A pull request of a board's repository as GitHub told it when it was read, and what arming it would meet: `ref` (`owner/name#42`) is what
    a card armed from it keeps; `card`, the card that arms it (`refusal` ARMED) or holds it by its `pr` artifact (HELD); `refusal`, the code
    that says why it may not be armed (FORK, CLOSED, MERGED, HEAD, ARMED, HELD; empty: it may; a draft may), `why` its words. `last_type`:
    the type of the last card armed from a pull request on this board, empty when none (what a person is offered first)."""

    ref: str
    number: int
    title: str
    url: str = ""
    body: str = ""
    state: str = "open"
    head: str = ""
    base: str = ""
    author: str = ""
    draft: bool = False
    card: int | None = None
    refusal: str = ""
    why: str = ""
    last_type: str = ""


class ArmablePulls(View):
    """The pull requests of one of a board's pull groups, read on GitHub now in the board's repository, the newest first, each with the card
    that arms or holds it: what a card is armed from, as `ArmableIssues` are. `last_type`: see `ArmablePull`."""

    board: str
    group: IssueGroupView
    repository: str
    pulls: list[ArmablePull]
    last_type: str = ""


class ArmableIssues(View):
    """The issues of one of a board's groups, read on GitHub now in the board's repository, the newest first, each with the card armed
    from it: what a card is armed from."""

    board: str
    group: IssueGroupView
    repository: str
    statuses: list[str]  # the statuses the issues have on their projects, each once: what the dialog may filter on
    issues: list[ArmableIssue]


class JournalLine(View):
    """One line of a card's journal, as a person reads it (`journal.read`): when, who wrote it (`actor`, its key; `actor_name`, what a
    person reads), what kind, its text (a state's word, a title, the name a file was deposited with, a decision in words, a reason), the
    card it is about (its number, title and board) and the state the card was at once it was written (`state`, the one a `state` line
    enters; `state_label`, as its board names it now). An artifact's line has its type and the type's label on the board (its `id`
    fetches its file); a decision's has its id, its option, whether that option was green, and its note; an answer's, its option and
    note; a line of a kind its card's type declares (ADR 0022), the kind's label, and, when its kind answers another,
    the place of the line it answers (`to`)."""

    id: int
    at: str
    actor: str
    actor_name: str
    kind: str  # one of the core's kinds, or a kind the card's type declares
    text: str = ""
    card: int
    card_title: str
    board: str = ""
    state: str = ""
    state_label: str = ""
    artifact: str = ""
    label: str = ""
    decision: str = ""
    option: str = ""
    green: bool = False
    note: str = ""
    to: int = 0


class Write(BaseModel, Writes["Written"]):
    """A line written to a card's journal: a kind its type declares, and its text; `to`, the place in the journal of the line it
    answers, when its kind answers another, and for no other kind."""

    kind: str = Field(min_length=1)
    text: str = Field(min_length=1)
    to: int = Field(default=0, ge=0)
    files: list[Attachment] = []  # kept by the card, named by the line and told with its text (ADR 0080)


class Written(View):
    """A line written, and what telling came to (as for a decision, `Decided`): the card's handler, or whom the line answers asked."""

    entry: JournalLine
    told: str = ""
    why: str = ""


class Progress(BaseModel, Writes["JournalLine"]):
    """Where a card is, in a few words on one line: a line of the core's kind `progress` (ADR 0023), told to no one."""

    text: str


class Walk(BaseModel, Writes["Written"]):
    """The Director validates (`on`) or reopens a step of a walkthrough the card holds: its deposit (`artifact`) and the place of the
    step in it (`step`, from 1). A line of the core's kind `walk`, told to no one."""

    artifact: int
    step: int
    on: bool = True


class Frame(BaseModel):
    """The size of a prototype's frame when a zone was drawn on it (card 460): whole CSS pixels, 1 to 10 000, the box the proportions of
    the zone are those of. Written beside the zone as `frame: "960x480"` (`text`)."""

    model_config = ConfigDict(extra="forbid", strict=True)

    w: int = Field(ge=1, le=10_000)
    h: int = Field(ge=1, le=10_000)

    @property
    def text(self) -> str:
        return f"{self.w}x{self.h}"


class Comment(BaseModel, Writes["Commented"]):
    """A comment on an artifact deposited on a card (its line in the journal): on a capture (`line` 0), a text, a mark (`conform` or
    `adjust`, the Director's alone), or both; the former key `validated` is refused, with a word that points to `mark`; on a line of a file's text (`line` from 1, counted as `ArtifactSource` does), or a range of lines (`end_line`, from `line` to the
    file's end), a text, a mark (read *validée* or *invalidée*), or both, one mark at most for a line; on a box of a
    dag (`box`: its id, `line` 0, no mark), a text, which sends nothing and settles nothing; on a zone of a capture (`zone`: a place in
    proportions of the image, `x,y,w,h` as text or the four numbers; a point when `w = h = 0`), a text and never a mark (ADR 0033, card 184);
    on a prototype the zone is in proportions of its frame as shown, and `frame` is that frame's size in pixels, when known (card 460).
    On a line, `excerpt` names the words the comment is on, told to the handler and kept in the journal (card 524): `ANCHOR_MAX` at most,
    a blank one is none, and with a `mark` or without a `line` it is refused (`COMMENT_EXCERPT`). `nth` is the rank of that passage among its
    occurrences in the lines' text as the console showed it (from 1, none is the first); without words it is refused too."""

    artifact: int
    text: str = ""
    mark: Mark | None = None
    line: int = Field(default=0, ge=0)
    box: str = ""
    files: list[Attachment] = []  # kept by the card, named by the comment's line and told under it (ADR 0080)
    end_line: int | None = Field(default=None, ge=1)  # the last line of a range that starts at `line`
    zone: Zone | None = None  # the place of a capture or of a prototype's frame the comment is made on
    frame: Frame | None = None  # the size of the prototype's frame the zone was drawn on, when known (card 460)
    excerpt: str = ""  # the words of the line's text the comment is on, as the console showed them (card 524); a line comment, no mark
    nth: int | None = Field(default=None, ge=1)  # the rank of the excerpt's occurrence in the lines' text (card 524); none: the first

    @model_validator(mode="before")
    @classmethod
    def _no_validated(cls, data: object) -> object:
        """The former key `validated` is no longer a mark: refused, so that a console in cache or an old `--batch` does not lose it."""
        if isinstance(data, dict) and "validated" in data:
            raise ValueError("`validated` n'existe plus : une appréciation s'écrit `mark`, `conform` ou `adjust`")
        return data


class Comments(BaseModel, Writes["Commented"]):
    """A send of comments on artifacts deposited on a card, all or none, told to its handler in one message (`COMMENT_MAX` at most)."""

    comments: list[Comment]


class Commented(View):
    """Comments written in the journal (one line each: what each says, per capture), and what telling the card's handler came to (as `Answered`)."""

    text: str
    count: int = 1
    told: str = ""
    why: str = ""


class ReviewComment(BaseModel, Writes["Reviewed"]):
    """A comment on a line of the card's diff, on a range of consecutive lines (ADR 0053), or on the whole file: the file, the line's number
    on a side (`new`: what was added or kept; `old`: what was removed), `end_line` its last line when it is a range, and the comment.
    `line` 0, the default, is the file (card 332, as `Comment.line` on an artifact): it has no `end_line` and no `old` side."""

    path: str = Field(min_length=1)
    line: int = Field(default=0, ge=0)
    side: Literal["new", "old"] = "new"
    text: str = Field(min_length=1)
    files: list[Attachment] = []  # kept by the card, named by the comment's line and told under it (ADR 0080)
    end_line: int | None = Field(default=None, ge=1)
    pull: int = 0  # the read it was written on, as `CardChange.pull` says it (card 319); 0: the default read


class Review(BaseModel, Writes["Reviewed"]):
    """A review: comments on lines of the card's diff, all or none, told to its handler in one message (`REVIEW_MAX` at most)."""

    comments: list[ReviewComment]


class Branch(BaseModel, Writes["Branched"]):
    """What a card declares of one repository's diff (ADR 0103): the `head` it is read on, the `base` it is compared with (empty: the
    repository's default branch, not declared), and the repository's id (empty: the default one). A name is a branch's exact name."""

    head: str
    base: str = ""
    repository: str = ""


class Reviewed(View):
    """A review written in the journal (`count` comments), and what telling the card's handler came to, once for all of them
    (as `Answered`)."""

    count: int
    told: str = ""
    why: str = ""


class Decide(BaseModel, Writes["Decided"]):
    """A decision taken on a card: a decision its board declares, one of its options, and a note (that option may ask for one)."""

    decision: str = Field(min_length=1)
    option: str = Field(min_length=1)
    note: str = ""
    seen: int = Field(
        ge=1
    )  # the place of the last line of the card's journal the Director read (`CardDetail.seen`): a line that changed the gate since refuses it, STALE (ADR 0102)
    ask: Ask | None = None  # what the Director asks for the next step, written with the decision, or neither (the Director alone)
    files: list[Attachment] = []  # kept by the card, named by the decision's line and told with its note (ADR 0080)
    comments: list[Comment] = []  # a send of comments written with the decision, before it, in its transaction (card 349)
    review: list[
        ReviewComment
    ] = []  # the comments on lines of the card's diff, written with the decision after those, in its transaction (card 560)


class Pruned(View):
    """What `Cards.deposits.prune` did: the lines of the artifacts whose files it dropped, and those of earlier versions it kept because the Director
    commented them."""

    card: int
    dropped: list[int]
    kept: list[int]


class DecisionTaken(View):
    """A decision taken on a card, as it was taken (`journal.taken`): the decision and the option (and in words, as the board named them
    then), whether that option was green, its note, when and by whom."""

    id: int
    decision: str
    option: str
    text: str
    green: bool = False
    note: str = ""
    at: str
    actor: str
    actor_name: str = ""


class VersionView(View):
    """A version of a type of artifact on a card: its deposits since the last decision taken on that type (numbered from 1), and the
    decision that closed it (None: none yet, it is the current one)."""

    n: int
    deposits: list[ArtifactView]
    decision: DecisionTaken | None = None
    commit: str = ""  # captures: the commit the version is (full hash) and its date; empty on a version from before
    commit_at: str = ""
    conform: int = 0  # captures: how many of its keys and configs the Director last marked `conform` at this commit
    adjust: int = 0  # … and `adjust`
    proofs: list[
        ProofView
    ] = []  # captures: what the version proves, key by key and config by config, each with its two sides (a missing side is None)


class ArtifactsOfType(View):
    """A type of artifact its board declares, as the card holds it: its label, its form, how many files were deposited, its versions
    (oldest first), whether a decision awaited is taken on it, and how many questions of its current version are asked (`questions`), answered (`answered`, a free answer included) and open."""

    type: str
    label: str
    form: str = "file"
    description: str = ""  # what its board says it must hold
    cite: bool = True  # false: its words do not cite it in the thread, its address does (`cite = false`)
    count: int = 0
    awaited: bool = False
    open: int = 0
    questions: int = 0
    answered: int = 0
    versions: list[VersionView] = []


class ArtifactGroup(View):
    """The types of artifact of a category its board declares (`group`; empty: none), in the board's order."""

    label: str = ""
    types: list[ArtifactsOfType]


class Visit(View):
    entered: str
    left: str | None = None  # None: the card is there now


class CourseStep(View):
    """A state of the card's board on its course: its visits (read from its journal), the time spent there (to now for the current
    one), and whether the card is there, was there, or never went."""

    state: str
    label: str
    status: Literal["current", "visited", "never"]
    visits: list[Visit] = []
    seconds: int = 0


class CourseDecision(View):
    """A decision on the card's course, before the state it opens (`before`) and under the stage that state is in (`opens`: what its green
    option opens). Awaited by the card, taken (with the option, and whether it is green) or to come; its pieces stand under it."""

    decision: str
    label: str
    status: Literal["awaited", "held", "taken", "upcoming"]
    option: str = ""
    option_label: str = ""
    green: bool = False
    before: str
    opens: str
    pieces: list[PieceView] = []


class CourseStage(View):
    """A stage of the card's course, cut by the decisions of its type (`cycle.course`): the states it holds are its small steps, in order,
    the decisions that stand in it, the pieces placed in it (by their type and role: the page reads the rest of `groups`). Current if the
    card is at one of its states, else visited if it went to one, else never; `seconds` is the time spent in all of them. `result`: the
    stage that judges the result. A state the card went to that its type no longer carries comes in a last stage (`journal.OFF_BOARD`)."""

    stage: str
    label: str
    status: Literal["current", "visited", "never"]
    seconds: int = 0
    steps: list[CourseStep] = []
    result: bool = False
    decisions: list[CourseDecision] = []
    pieces: list[PieceView] = []


class AwaitedView(DecisionView):
    """A decision the card awaits, since when (the last deposit of what it is taken on), for how long now, and those deposits."""

    since: str = ""
    waiting: int = 0
    deposits: list[ArtifactView] = []


class WaitingLine(WaitingView):
    """A line of the card's journal that waits for its answer: what its board's rules say of it (`WaitingView`: its
    place, its kind, who may answer, the kinds the Director may answer with) and the line itself: what it says, when and by whom. Not
    a questionnaire's question (`QuestionView`), which an answer of the core's kind `reply` settles."""

    text: str
    at: str
    actor: str
    actor_name: str = ""
    agent: str = ""  # the agent that plays the session which wrote it, empty when none does (`actor` is a session's id, not an agent's)
    has_face: bool = False  # that agent's persona has a face to fetch


class Answer(BaseModel, Writes["Answered"]):
    """An answer to a question of a questionnaire deposited on a card (its line in the journal): an option of it, a note, or both."""

    artifact: int
    question: str = Field(min_length=1)
    option: str = ""
    note: str = ""


class Answers(BaseModel, Writes["Answered"]):
    """A batch of answers with a closing word for the card's handler, said once for all of them (empty: none)."""

    answers: list[Answer]
    closing: str = ""
    files: list[Attachment] = []  # one list for the whole send, carried by the closing line (ADR 0080)


class DepositedFile(View):
    """A file of a deposit as it was deposited: its name and its text; a file that is not text (a capture) says where it is kept
    (`path`); a link, its address (`url`)."""

    name: str
    text: str = ""
    path: str = ""
    url: str = ""


class Deposited(View):
    """The last version of a type of artifact as it was deposited: the type and its label as its board declares it, its form, the
    version's number, and its files (a link, its address)."""

    card: int
    type: str
    label: str
    form: str
    version: int
    files: list[DepositedFile]


class Handoff(View):
    """The handoff of a card, which its type declares (`handoff = true`): the type of artifact and its label, and the number of the last
    version a green decision closed (0: none yet)."""

    card: int
    type: str
    label: str
    version: int


class Answered(View):
    """The answers written in the journal (`text`: each question and its answer in words, one a line; `count`: how many), and what
    telling the card's handler came to, once for all of them (`told`; empty: not told, `why` says why when it was refused)."""

    text: str
    count: int = 1
    told: str = ""
    why: str = ""


class Decided(View):
    """A decision taken, and what its telling the card's handler came to (`told`: started, resumed, queued, held; empty: not told,
    no handler or it took the decision itself, or refused, `why` says why)."""

    taken: DecisionTaken
    told: str = ""
    why: str = ""


class RecapView(View):
    """The recap a finished card keeps (`Cards.recap_of`): the file's text, the archivist's words then Debussy's figures, when it was
    written and by whom (a party, as every view shows one). The last one written stands."""

    card: int
    text: str
    at: str
    by: str
    by_name: str

    @classmethod
    def of(cls, card: int, text: str, line: Entry, names: Mapping[str, str]) -> RecapView:
        return cls(card=card, text=text, at=line.at, by=key(line.actor), by_name=shown(line.actor, names))


class LinkState(View):
    """The link deposited at line `id` of a card's journal, read when asked (`Cards.links`): `kind` its source, read from its address alone and
    kept in no ledger (`pull` a pull request of GitHub, `gh` or not; `notion`, `claude`; `link` anything else); for a pull request, what GitHub
    says of it, `state` open, merged or closed and `title` its title, both empty when it cannot be said (no `gh`) and for every other
    source."""

    id: int
    kind: str = "link"
    state: str = ""
    title: str = ""
    merge: MergeView | None = (
        None  # what the Director may merge on it (card 471), the same view as the diff's; None: no recipe, or no longer open
    )


class CardLinks(View):
    """The links deposited on a card, each with what GitHub says of it now (`Cards.links`)."""

    links: list[LinkState]


class DepositCount(View):
    """A type of artifact the card's type declares that the card carries or is still asked for: how many files of it were deposited
    on the card (0: none yet), and whether the Director demanded it and it is not served yet (`asked`: required or optional)."""

    id: str
    label: str
    count: int = 0
    asked: Literal["", "required", "optional"] = ""


class AgentAtWork(View):
    """An agent at work on a card besides its handler: its id, its name and its newest session at work (its id, what a click follows)."""

    agent: str
    agent_name: str
    session: str


class CardJob(View):
    """A live job of the queue a card's sessions asked for, in `CardActivity.jobs`: its two stamps, never added up (the wait in line
    runs from `requested_at` to `started_at`, or to now while it waits; the run from `started_at` to now), its `place` in line (0: it
    runs) and `long_at`, when its wait in line turns long (the domain's threshold, for a console that moves the clock on)."""

    id: int
    command: str  # cut by the domain
    running: bool
    place: int = 0
    requested_at: str
    started_at: str = ""  # empty while it waits its place
    long_at: str


class CardActivity(View):
    """What a card is doing now (ADR 0023), computed by the brick, never kept: its activity (`word`), since when (`since`, a stamp),
    whether it has awaited the Director longer than its board allows (`late`), whether it is stalled (`stalled`, ADR 0046), whether the Director put it aside (`paused_since`, ADR 0059), its handler (its session's id, what a link
    follows, its name and the agent that plays it; empty: none), how many of its sessions and of their trees are in a run (`active`) and what they cost, the
    types of artifact its type declares that it carries or is still asked for (`deposited`, in the type's order), with how many of each were deposited, and its last progress and when it was said. `at_work` names the agents that work on
    the card now besides its handler: those whose sessions, or their delegations', start or run, or whose tree works; each once, the first to come first. Stewards are not among
    them (`kept_by`), and their number may differ from `active`."""

    word: ActivityWord
    since: str = ""
    late: bool = False
    stalled: bool = False  # its handler stopped without a word for longer than its board's watch allows (ADR 0046)
    kept_by: str = ""  # the steward that holds the card now (its assignment's name): the stage steward of `handed`, or the task steward its stop under way was told to (card 56); empty: none
    waits_for: str = ""  # who it waits for (`director`, `handler`, `queue`, `stage`), and what (`waits_on`), read from its states, decisions, artifacts and journal; empty: nothing is identified
    waits_on: str = ""
    waits_at: str = (
        ""  # since when it waits for it, when that has a stamp of its own (the barrier that holds its handler); empty: dated by `since`
    )
    handler: str = ""
    handler_name: str = ""
    handler_agent: str = ""  # the agent that plays it (its id, as the board's team says it); empty: none
    active: int = 0
    at_work: list[AgentAtWork] = []  # the agents at work on it now besides its handler, the first to come first; empty: none
    participants: list[AgentAtWork] = []  # every agent that took part besides its handler, at rest or at work
    cost_usd: float = 0.0
    deposited: list[DepositCount] = []
    progress: str = ""
    progress_at: str = ""
    paused: bool = False  # it waits in line at a state that is paused (`turn`: its place), for the pause to be lifted
    turn: int = 0  # its place in its board's queue, from 1 (the next to start); 0: it does not wait for a place
    paused_since: str = ""  # the Director put it aside at this stamp (word `paused`, ADR 0059); empty: it is not
    paused_reason: str = ""  # why, in his words (empty: none given, or it is not)
    failure: str = ""  # word `failed`: why the engine stopped its handler's run, a tool missing at launch; empty for any other failure
    quota_cut_at: str = (
        ""  # its handler's last run was cut by the quota at this stamp: it waits for it, read `queued` (ADR 0094); empty: it was not
    )
    missed: list[
        Literal["cost", "lead", "stay"]
    ] = []  # the figures the pass judged over their target (ADR 0078), read from what it kept, never recomputed
    jobs: list[
        CardJob
    ] = []  # its live jobs, whatever its handler does: those that run (the oldest asked first), then those in line, by place


class CardAgent(View):
    """An agent that intervened on a card (`CardDetail.agents`): its id (its role), who speaks (its persona's name, else its id), whether
    it has a face to fetch (`Assignments.face`), its role and the description of it (`title`, `description`, its persona's, empty when the
    file writes none and for "Sans agent"), its newest session on the
    card and that session's status, and its interventions: how many of its sessions worked there (handler, delegations, and any
    agent whose session wrote on the card, a steward or an archivist among them); `sessions` lists them, the newest first. The
    sessions of no agent (given by hand) make a last entry with an empty `id`, named "Sans agent"."""

    id: str
    name: str
    has_face: bool
    session: str
    status: str
    interventions: int
    sessions: list[SessionView] = []
    title: str = ""
    description: str = ""


class SubCardView(View):
    """A sub-card in its split (ADR 0069): where it stands (`state`, and the `column` of its board that holds it, empty if none does),
    how it ended (`outcome`: "success" or "failure" at an end state, "": in progress) and what it is doing now (`word`)."""

    id: int
    title: str
    state: str = ""
    column: str = ""
    outcome: str = ""
    word: ActivityWord


class CardSplit(View):
    """A card cut into sub-cards (ADR 0069), read from the parent card or from any of them: the parent (`parent`, her `title`), her
    sub-cards not archived in order, how many are `done` (at an end state, whatever the outcome), how many in all (`total`) and how
    many `waiting` for the Director (`asks` or `awaits`). Computed by the brick, never kept. On a board's page (`CardsOnBoard.splits`) it
    also says the `columns` it spans, by id in the board's order: the parent card's and those holding a grouped sub-card (`SplitGroup`);
    empty on a card's own page."""

    parent: int
    title: str
    cards: list[SubCardView]
    done: int = 0
    total: int = 0
    waiting: int = 0
    columns: list[str] = []


class MeasureFigure(View):
    """A named number of a measure (ADR 0072): `name` is its word, `value` an integer or a ratio."""

    name: str
    value: int | float


class MeasureRow(View):
    """One of the eight metrics of a card's measure, always present, in a fixed order. `card` is what the card changed (its delta) and
    `repo` the repository's own reading; each is None when the measure does not give it (never 0). `structure`'s `card` is what moved against the merge-base, [] when nothing did."""

    metric: Metric
    card: list[MeasureFigure] | None = None
    repo: list[MeasureFigure] | None = None
    files: list[str] = []  # the files the card's reading names (the concentration's: above their p95 and growing), by path
    head: int | float | None = None  # the headline figure of what the card changed (`measure.heads`); None: absent, never 0
    reads: Literal["value", "zero", "unchanged", "absent"] = "absent"
    why: Literal["", "fast", "unreadable", "baseless", "no_patch"] = ""  # why it is absent, when the measure knows
    usual: UsualRangeView | None = (
        None  # the usual range of this figure frozen when the line was written; None: none was (before card 261, or untracked)
    )
    # The figure read against its range when its board tracks it (card 262), decided by Cycle alone: `out`, a bound crossed on the side the
    # board watches (false with no range, no value, or beyond a bound nobody watches); `delta`, the signed gap to the bound crossed (0 inside);
    # the `side` that worries (None: not tracked) and the `source` of the bounds, the `usual` range or a fixed `target` ("": not tracked).
    out: bool = False
    delta: float = 0
    side: Literal["high", "low", "both"] | None = None
    source: Literal["", "usual", "target"] = ""
    # The state of the reading in one word, decided once (card 263), so that no screen deduces it from a value and a bound: `out`, `in` its
    # range or its target, `short` (tracked, no range yet: too little history), `absent` (no value, `why` says why when it knows), `plain` (not tracked).
    state: Literal["in", "out", "short", "absent", "plain"] = "plain"


class ContractShot(View):
    """Where a capture that cites a criterion stands: its type, the version of that type and the key and config the captures tab opens on."""

    type: str
    version: int
    key: str
    config: str = ""
    label: str = ""


class ContractCell(View):
    """One proof a criterion promises; `state` is what it stands at: `promised` (nothing said yet, or the plan's promise not yet judged),
    `verified`, `to_see` (a capture cites the criterion: a capture is never verified), `unproven` (at validation, something promised was not found) or `unmeasured`. The `structure` cell says what the plan
    promised that the measure found (`found`) and did not (`missing`), each as the plan writes it (`card`, `+a→b`, `+brick:Name`), and
    `why` the measure could not say (`console` or `tool`; empty when the measure has no structure at all). The `test` cell is `verified`
    with the `tests` that ran, or `unmeasured` (`why` `fast`: the fast track does not run the suite that holds it) when they only exist
    in the sources."""

    proof: Literal["test", "capture", "structure"]
    state: Literal["promised", "verified", "to_see", "unproven", "unmeasured"] = "promised"
    found: list[str] = []
    missing: list[str] = []
    why: Literal["", "console", "tool", "fast"] = ""
    shots: list[
        ContractShot
    ] = []  # the `capture` cell, `to_see`: the proofs of the last version whose `expect` cites the criterion (card 309)
    tests: list[str] = []  # the `test` cell: the tests that declared the criterion and ran, each `suite:name` (card 309)


class ContractFinding(View):
    """A finding of the review (`[Rn: C3]`): its id, the line it stands on, what it says, the criteria it names and where to open it: the
    type, the version and the artifact (its id) of the review's last deposit (card 309)."""

    id: str
    line: int
    text: str
    criteria: list[str] = []
    type: str
    version: int
    artifact: int


class ContractRow(View):
    """One criterion of the contract: its id (`C3`), its text, and its cells in the canonical order of the proofs: the promised ones, and a box a test or a capture drew itself."""

    id: str
    text: str
    cells: list[ContractCell]
    tickets: list[
        str
    ] = []  # the plan's tickets that carry it, in the plan's order; none before the plan, or for a criterion framed after it
    state: Literal["verified", "to_see", "promised", "unmeasured", "unproven", "contested"] = (
        "promised"  # its worst box, a finding on it making it contested first (card 309): the order is contract.WORST
    )
    findings: list[
        ContractFinding
    ] = []  # the findings of the review's last deposit that name it: the row is contested (card 309); its boxes keep their state


class ContractPromise(View):
    """The size of what a plan promises: the distinct bricks, edges and interfaces its tickets name together."""

    bricks: int
    edges: int
    interfaces: int


class ContractOutside(View):
    """Structure the measure found that no ticket promises, by brick or by edge, never by file: a `brick` (`files` it touched, and the
    interface names moved under it, `names`, signed) or an `edge` (`+a→b`, `-a→b`)."""

    kind: Literal["brick", "edge"]
    name: str
    files: int = 0
    names: list[str] = []


class ContractView(View):
    """A card's contract as its framing promises it: the type of artifact that carries it (where its page places it), the count
    (`criteria`; `promised`, the proofs promised in all) and a row per criterion, in the order of its file. Computed once, by `card.contract`."""

    type: str
    criteria: int
    promised: int
    rows: list[ContractRow]
    tickets: int = 0  # the tickets of the plan deposited; 0 before it
    promise: ContractPromise | None = None  # the size of the plan's promise; None before the plan
    commit: str = ""  # the commit the last measure was taken at (short): what a verified test box was verified on; empty before a measure
    tally: dict[
        str, int
    ] = {}  # the rows by state (`verified`, `to_see`, `contested`, `unproven`, `unmeasured`, `promised`) and the findings `off` contract, a zero left out (card 309)
    judged: bool = (
        False  # the card is at its validation: a promise nothing proved is `unproven` and the console shows the tally (card 309, D6)
    )
    off: list[ContractFinding] = []  # the findings of the review that name no criterion of the contract (« Hors contrat »)
    outside: list[ContractOutside] = []  # the structure measured that no ticket promises (« Hors contrat »); none before a measure
    structure: dict[
        str, int
    ] = {}  # the structure cells by state (`verified`, `promised`, `unproven`, `unmeasured`); empty while all are `promised` and none was judged


class CardMeasure(View):
    """A card's last measure (ADR 0072): where it comes from, then its eight metrics in their fixed order."""

    at: str  # when its line was written (UTC)
    commit: str  # short
    dirty: bool  # the tree held more than its commit
    suite: Literal["fast", "full", ""]  # "": a line written before card 259, its suite and its reference not recorded
    reference: int | None  # the card compared with; None: none (the first measured of its board), or not recorded
    based: bool = True  # a base was found (without one the card's own reading says nothing)
    report: Literal["given", "unreadable", "none"] = (
        "none"  # its repository's report: given, unreadable, or none when the board's steps write none
    )
    rows: list[MeasureRow]


class QualityHot(View):
    """A hot spot of the repository (ADR 0072): a file, the cards of the window that touched it and its lines in the tree measured."""

    path: str
    cards: int
    lines: int


class QualityPoint(View):
    """The repository as a card's final measure reads it, the card ended in success at `at`: `values` are the repository's own figures,
    by `<metric>.<figure>` (`lines.source`, `complexity.python`…), those the measure gives and no other (absent, never 0)."""

    card: int
    at: str
    commit: str
    values: dict[str, int | float]


class UsualPoint(View):
    """A card's figure on the trend of a tracked figure (card 261): `counted` when it is among the values its band was learned from
    (its suite, the thirty most recent); false for the other suite, a line with no suite, or one beyond the thirty."""

    card: int
    at: str
    value: float
    counted: bool


class UsualView(View):
    """A figure the board tracks (ADR 0078, card 260): its `name` in Card's vocabulary, the `side` that worries and the targets fixed by
    hand, in the unit of the figure (None: none). Literal like `GapView.measure`: the view takes no type of Cycle. From card 261 it
    carries its trend: the `suite` the board's last measure was taken by, the `range` now (the one the next measure will freeze, or the
    fixed target with `n` 0; no low and no high: insufficient history; None for the cost, the lead and the stay, which have no trend
    here) and its `points`, the oldest first."""

    name: Tracked
    side: Literal["high", "low", "both"]
    low: float | None = None
    high: float | None = None
    suite: Literal["fast", "full", ""] = ""
    range: UsualRangeView | None = None
    points: list[UsualPoint] = []


class QualityTrend(View):
    """What a board's repository did over its cards (ADR 0072): `points`, the final measures of the cards that ended in success, in the
    order of their end (the last 50); `hot` the five hot spots of the last point and `hot_share` their share of the weight; and
    `time_median_s`, the median of `time.total` over the measures the board took in the last 7 days (None: no duration to draw it from);
    `usual`, the figures the board's file tracks (ADR 0078): read from the file, so there with no point at all."""

    board: str
    points: list[QualityPoint]
    hot: list[QualityHot]
    hot_share: float = 0.0
    time_median_s: float | None = None
    usual: list[UsualView] = []


class GapView(View):
    """A card's figure beside the target its board sets it (ADR 0078): the `measure` (`cost`, `lead` or `stay`), the `state` it is read
    in (`stay` alone, with its `state_label`), its `value` and its `target`, in dollars for a cost and in seconds for the others; `over`:
    above its target, `delta` by how much (negative: under). The lead and the stay of a card under way are the time elapsed when it was
    read, frozen there. Indicative: nothing is refused or moved for it."""

    measure: Literal["cost", "lead", "stay"]
    state: str = ""
    state_label: str = ""
    value: float
    target: float
    over: bool
    delta: float  # the signed gap to the bound crossed: 0 inside the target (the same for every figure read against a range)
    # The whole contract of a figure read against its range, as a `MeasureRow` gives it (card 263), decided once by Cycle (`Gap.reading`): the
    # `kind` of its bounds (`target`, a ceiling the board fixed; `usual` is for a learned range), `status` (`out`, `within`, `unranged`), its
    # `low` and `high` bounds (None: none), the `n` values behind a learned range (0 for a target), the `side` that worries, `out`, and the
    # `source`, the same word as `kind`.
    kind: Literal["usual", "target"] = "target"
    status: Literal["out", "within", "unranged"] = "within"
    low: float | None = None
    high: float | None = None
    n: int = 0
    side: Literal["high", "low", "both"] = "high"
    out: bool = False
    source: Literal["usual", "target"] = "target"

    @classmethod
    def of(cls, g: Gap, label: str = "") -> GapView:
        r = g.reading
        return cls(
            measure=g.measure,  # type: ignore[arg-type]
            state=g.state,
            state_label=label,
            value=g.value,
            target=g.target,
            over=g.over,
            delta=g.delta,
            kind=r.source,
            status=r.status,
            low=r.low,
            high=r.high,
            n=r.n,
            side=r.side,
            out=r.out,
            source=r.source,
        )


class RangeSignal(View):
    """How many of a card's figures are out of their range (card 262), counted once, here, so the rail and the tab say the same: `out` the
    figures that cross a bound on a side the board watches (a figure of the last measure, or a cost, a lead or a stay above its target),
    `of` the figures read, `others` those read that are not out (in their range, or with none yet), `outside` whether any is out (the card is
    out of range: the one word a screen reads its attention from), `unranged` those with no range yet and `n` the fewest values behind one of them,
    `need` the values a range asks.
    Told, never a verdict: nothing is refused for it."""

    out: int = 0
    of: int = 0
    others: int = 0
    outside: bool = False
    within: bool = False  # every figure read is within its range (`of` above 0, none out, none without a range yet): the one word « all in range » is said from
    unranged: int = 0
    n: int = 0
    need: int = USUAL_MIN


class CardMarkFile(View):
    """A file a mark holds: the deposit's place in the journal (`?f=` of its page), its name, whether pruning dropped it."""

    id: int
    name: str
    pruned: bool = False


class CardMark(View):
    """A mark of the card in its handler's thread (`card.marks`): a deposit, put where the thread was when it was made. `where` says
    the anchor: `lead` (before the handler's first run, or no thread), `during` a run (before its reply), `reply` (under the reply of the run,
    `run`, that ended last before it); `version` is the one the mark stands for (0: nothing deposited), `latest` the type's last."""

    kind: Literal["deposit", "cite"]
    where: Literal["lead", "during", "message", "reply"]
    run: int = 0  # the handler's run (its number); 0 with `lead`
    message: int = 0  # `message`: the place of the message that cites
    type: str
    label: str
    form: str
    version: int = 0
    latest: int = 0
    state: Literal["current", "replaced", "absent", "missing"] = "current"
    at: str = ""
    actor: str = ""
    actor_name: str = ""
    files: list[CardMarkFile] = []


class CardLot(View):
    """The lot of its board a card is carried by (card 568): its name, its goal and its state, `open` or `landed`."""

    name: str
    goal: str
    state: str


class CardDetail(View):
    """A card, its journal (oldest first), its assignments' sessions (newest first, archived ones too, with those it owns directly) and its
    handler's current session among them, its artifacts and the decisions taken on it (oldest first), and on a board each other
    state of it with why the board refuses it now (empty on no board: any word is a state), the decisions it awaits (since when, on
    which deposits) and the lines of its journal that wait for an answer (`waiting`). What its page draws: its course
    cut by the decisions of its type (`since`: when it entered the one it is at), its artifacts by category and type, with their versions, and how
    long the Director took over the decisions taken (`waited`, seconds); and what it is doing now (its activity)."""

    card: CardView
    lot: CardLot | None = None  # the lot that carries it, as its board keeps it; None: none
    lots: list[str] = []  # the open lots of its board, what the rail offers (empty: none, or on no board, or archived)
    title_provisional: bool = False  # its title is the first line of its brief, until the first `renamed` line
    board_name: str = ""  # its board's name, what a person reads (empty on no board)
    board_icon: str = ""  # its board's icon, a name of Lucide's (empty on no board)
    activity: CardActivity
    journal: list[JournalLine]
    sessions: list[SessionView]
    handler: SessionView | None = None
    type: CardTypeView | None = None  # what it carries, as its board declares its type; None on no board
    outcome: str = ""  # at an end state: "success" or "failure", its board's judgement; "": in progress (or on no board)
    stray: bool = False  # off its type's path (or its type no longer declared): its board's steward puts it back
    retypes: list[RetypeView] = []  # each other type of its board, and why it may not take it now (empty: it may)
    writable: list[JournalKindView] = []  # the kinds of line the Director may write to its journal on his own (not an answer: `waiting`)
    artifacts: list[ArtifactView] = []
    decisions: list[DecisionTaken] = []
    moves: list[MoveView] = []
    gates: list[GateView] = []  # the gate of each state ahead of it: open, or who holds it and what is missing (`cycle.rules.gates`)
    awaited: list[AwaitedView] = []
    artifacts_first: list[
        str
    ] = []  # the artifact types its board has its cards read first in each step (card 556); empty: the course's order
    held: list[HeldView] = []  # the decisions asked and not receivable yet, each with why (`cycle.rules.held`)
    waiting: list[WaitingLine] = []
    course: list[CourseStage] = []
    since: str = ""
    groups: list[ArtifactGroup] = []
    waited: int = 0
    ask_steps: list[StepView] = []  # the steps a demand may aim at (ahead on its type's path, applying demands): what the console offers
    demands: list[DemandedView] = []  # the artifacts the Director demanded, step by step: required, deposited, missing (its board's rule)
    agents: list[CardAgent] = []  # the agents that intervened on it, the first to come first (the Director may talk to each)
    recapped_at: str = ""  # when its last recap was written; "": none (the text is `Cards.recap_of`'s: a file, read apart)
    split: CardSplit | None = None  # its split, as the parent card or as a sub-card (ADR 0069); None: it is in none
    measure: CardMeasure | None = None  # its last measure (ADR 0072); None: never measured, no row at all
    follows: list[int]  # the cards it follows (card 531), by number
    followed_by: list[int]  # the cards that follow it, by number
    contract: ContractView | None = None  # what its framing promises (card 308); None: its type declares no contract, or no framing yet
    targets: list[GapView] = []  # each target of its board that applies to it, read now (ADR 0078); empty: none applies
    signal: RangeSignal = RangeSignal()  # how many of its figures are out of their range (card 262), counted once for the rail and the tab
    tuned: Tuned | None = (
        None  # the tuning its handler runs with, each value with its origin (`Tuned`, worked out by Agent): None when its type offers none
    )
    seen: int = 0  # the place of the last line of its journal: what a decision is taken on (`Decide.seen`, ADR 0102)
    gate: int = 0  # the place of the last line that changes the gate of a decision (`journal.GATE`); a decision passes when `gate <= seen`
    marks: list[CardMark] = []  # its deposits placed in its handler's thread (`card.marks`): what the conversation tab draws
    walked: list[
        str
    ] = []  # the prints of the walkthrough steps the Director validated (`Step.print`): the last line `walk` of each says so


class DiffRow(View):
    """A line of a file's diff, addressable: `old` and `new` are its numbers on each side (None where it has none: a hunk header has
    neither, an addition no `old`, a removal no `new`); `text` is the line without its marker, a hunk header whole."""

    kind: Literal["hunk", "add", "del", "ctx"]
    old: int | None
    new: int | None
    text: str


class DiffComment(View):
    """A comment of a review on a line, a range of lines, or the whole of a file's diff (`line` 0: the file, `end_line` 0, side `new`, no
    anchor, never outdated while the file is in the diff), as the card shows it: where (`end_line` is `line` for one line), what, when and by whom. `anchor` is the text of its lines when it was made; `outdated`: they are no longer, whole and as they
    were, in the diff read now (the branch moved), so it is shown at the file's end."""

    line: int
    end_line: int
    side: Literal["new", "old"]
    text: str
    at: str
    actor: str
    actor_name: str
    anchor: str
    outdated: bool


class CardChange(View):
    """A file the card's branch changed: its lines added and removed, its rows, whether they were cut (the first 400 are kept), and the
    comments of the reviews made on its lines. `path` is the file's in its repository; a connected (not default) repository's file is
    led by that repository's id (`api/src/x.py`), the one name a review comment gives it."""

    path: str
    kind: Literal["edit", "write"]
    added: int
    removed: int
    rows: list[DiffRow]
    truncated: bool
    comments: list[DiffComment] = []
    repository: str = ""  # the id of the repository it is in, empty for a board that declares none (the instance's)
    nature: Literal["source", "test", "config", "docs", "generated"] = (
        "source"  # what it is for a reader, by its path (`measure.nature_of`)
    )
    pull: int = 0  # the artifact of the pull request chosen for its repository (card 319); 0 on the default read


class DiffPull(View):
    """A pull request deposited on the card for one repository (card 319): an option of the Diff tab's selector."""

    artifact: int  # its deposit's place in the card's journal (the last deposit of its address): what `pull` names
    number: int  # GitHub's, what a person reads
    url: str
    state: str  # open | merged | closed; empty: GitHub said nothing
    title: str
    read: bool  # the one its repository was read on: the one chosen, else the last


class MergeView(View):
    """What the Director may do with the pull request a repository was read on (card 471): `artifact` is its deposit (what the route and `--pull` name),
    `number`, `title` and `base` what a person confirms, `recipe`, `label` and `command` the recipe its type cites with its variables put in (what will
    run). `state`: `ready`, `running` (a merge is under way), `failed` or `interrupted` (the last attempt). `blocked` is `WORKING` while an agent
    works on the card (the button is dimmed, the reason in its tip). `by`, `by_name`, `at` are the last attempt's actor (key, name) and stamp;
    `code`, `outcome` and `tail` how it ended."""

    artifact: int
    number: int
    title: str = ""
    base: str = ""
    recipe: str
    label: str
    command: list[str]
    state: Literal["ready", "running", "failed", "interrupted"] = "ready"
    blocked: Literal["", "WORKING"] = ""
    by: str = ""
    by_name: str = ""
    at: str = ""
    code: int | None = None
    outcome: Literal["", "failed", "timeout", "unmerged"] = ""
    tail: str = ""


class PublishView(View):
    """What the Director may publish of his review on the pull request a repository was read on (card 545): `artifact` is its deposit (what the route and
    `--pull` name), `number` and `title` what a person confirms, `command` the recipe its type cites with its variables put in, `{review}` left as it is
    (what will run), `count` the comments he sent and no publication carried yet. `blocked` is `PUBLISHING` while a publication has begun and not ended
    (the CLI's `--settle` ends it) and `RECIPE` when the type cites none. `lines`, `body` and `at` tell the last publication that was published: how
    many comments went on their lines and in the review's text, and when."""

    artifact: int
    number: int
    title: str = ""
    command: list[str] = []
    count: int = 0
    blocked: Literal["", "PUBLISHING", "RECIPE"] = ""
    lines: int = 0
    body: int = 0
    at: str = ""


class DiffSource(View):
    """What the diff of one repository was read on (ADR 0103), one per clone read, in the order of the clones. `head` and `base` are the
    refs compared when found, else the names asked. `source` is the strongest that gave the head or the base (`declared`, `pull`, `parent` for a base lent by the parent card's declaration, `default`).
    `missing` names the one thing that stops the diff, the clone first, then the base, then the head (empty: nothing); `missing_from` says
    where that ref came from (empty for a clone) and `looked` where it was looked for (a clone: its path). `files`, `added` and
    `removed` are the header's counts."""

    repository: str
    repository_name: str  # the repository's GitHub name, owner/name, what a person reads; empty when the instance has none
    clone: str
    head: str
    base: str
    source: Literal["declared", "pull", "parent", "default"]
    missing: Literal["", "clone", "base", "head"]
    missing_from: Literal["", "declared", "pull", "parent", "default"]
    looked: list[str]
    files: int
    added: int
    removed: int
    pull: int  # the pull request deposited for the repository: its number (0: none), its address, and its state (empty: GitHub said none)
    pull_url: str
    pull_state: str  # open | merged | closed
    stale: bool  # the base was declared or read in the pull request, found on `origin/…`, and the fetch of this read did not work: as fresh as the last one that did
    fetched_at: str  # that last fetch of the clone, a UTC stamp; empty: unknown
    copied: bool  # read on the seat's copy of the repository, shown in `clone` as its `owner/name` (card 226): never `stale`, `fetched_at` says its age
    runner_name: str = ""  # the runner the card works at, as a person reads it (ADR 0106, D10); empty: the Hub's
    pulls: list[DiffPull] = []  # every pull request of the repository, in deposit order, when it has two or more; else empty, as before
    chosen: bool = False  # read on the pull request the Director chose, not on the default: the card's warning does not count it
    artifact: int = 0  # the deposit of the pull request read, 0 when none: what `merge` and the selector name (card 471)
    merge: MergeView | None = None  # what the Director may merge here; None: no recipe is cited, or the pull request is no longer open
    publish: PublishView | None = None  # what the Director may publish here (card 545); None: the pull request is not open


class OutdatedAnchor(View):
    """An anchor of a walkthrough whose lines are no longer what the diff holds (`CardDiff.outdated`): the artifact, the step and the
    anchor in it, the last two counted from 1."""

    artifact: int
    step: int
    anchor: int


class CardDiff(View):
    """What a card's branch changed (`Cards.diff`): its files, read from the clones of the card's board (the default repository's, then each connected one's). `branch` is the branch read,
    empty when the card has none (or its board or clone cannot say): then there is nothing to review. Dearer than `get` (it asks
    `git`), so it is read apart."""

    card: int
    branch: str = ""
    files: list[CardChange] = []
    sources: list[DiffSource] = []  # one per repository read: what it was read on and what, if anything, is missing
    outdated: list[OutdatedAnchor] = []  # the anchors of the card's walkthroughs the diff no longer says as they were deposited


class Branched(View):
    """A declaration written in the journal (`line`) and how its repository is read now (`source`, as `CardDiff.sources` says it)."""

    line: JournalLine
    source: DiffSource


class SessionHome(View):
    """Where a session belongs (`Cards.home`): the card whose work it is part of, and that card's board (`card` 0 and an empty
    title: none, the board's steward is the board's own, so only the board), or nothing at all: a session of no card or board."""

    card: int = 0
    card_title: str = ""
    board: str = ""
    board_name: str = ""


class CardListing(View):
    cards: list[CardView]  # the page asked for, newest first
    total: int = 0  # how many cards match, whatever the page
    board_name: str = ""  # the board's name when the list is of one board (its id if it does not read), else empty
    state_label: str = ""  # the state as its board words it when the list is of one state of a board, else empty
    activity: dict[int, CardActivity] = {}  # what each card of the page is doing, when asked for (`Cards.list(activity=True)`)
    outs: dict[
        int, int
    ] = {}  # with `activity`: of each card of the page that has figures out of their range, how many (`PlacedCard.out`, one rule); the others are not named
    has_out: bool = False  # with `activity`: whether any card of the whole list has a figure out of range (the head of the list says it, nothing is compared)
    out: int = 0  # with `activity`: how many cards of the whole list, every page, have one or more figures out of range; a count of cards, not a score


class WorkCard(View):
    """A card an agent serves on a board (`AgentWork`): its number, title and state as the board words it, and whether a session of the agent works on it."""

    id: int
    title: str
    state: str
    state_label: str
    working: bool


class WorkSession(View):
    """A session an agent holds on a board, not archived (card 171). `kind`: `card`, `post` (a steward's relief) or `talk`; `card` its number
    (0 when none); `what` the card's title or the post's label, empty for a conversation; `delegated`: it serves by a delegation."""

    session: str
    kind: Literal["card", "post", "talk"]
    card: int
    what: str
    state_label: str
    delegated: bool
    working: bool
    awaits: bool
    since: str
    said: str


class AgentWork(View):
    """What an agent does on a board: the cards it serves (`served`'s, in the order of the first line that cites them), its sessions there
    (the work first, the conversations last; what works, then the most recent), and `elsewhere`, its sessions held by an assignment off this board."""

    board: str
    agent: str
    cards: list[WorkCard] = []
    sessions: list[WorkSession] = []
    elsewhere: int = 0


class FoundCard(View):
    """A card found by `Cards.search`: what a line of a result shows, without its brief."""

    id: int
    title: str
    board: str = ""
    board_name: str = ""  # its board's name (its id when the board does not read; empty on no board)
    state: str = ""
    state_label: str = ""  # its state as its board words it (the id when the board does not declare it)
    archived: bool = False


class FoundCards(View):
    cards: list[FoundCard]  # best first: the exact number, the cards not archived, the title that starts with the text…


class AnswerReceipt(View):
    """Where the Director's answer to a question stands (`model.receipt`), told to whoever asked: its place (`line`) and the question's
    (`to`), its recipient (`recipient`, a session: the holder of the author's post now, `recipient_name`), `step` (`sent`, `read`: a run
    of the recipient started at `read_at`, `resumed`: it wrote on the card at `resumed_at`, saying `said`), when it was given (`at`),
    when it is lost (`lost_at`: five minutes after, empty when the recipient is in a run or has resumed) and until when the receipt is
    shown once resumed (`until`)."""

    line: int
    to: int = 0
    recipient: str
    recipient_name: str = ""
    step: Literal["sent", "read", "resumed"]
    at: str
    read_at: str = ""
    resumed_at: str = ""
    said: str = ""
    lost_at: str = ""
    until: str = ""


class PlacedCard(View):
    """A card on its board, the decisions it awaits, the lines of its journal that wait for an answer the Director may write (`waiting`: those, and no other, that
    make it `asks`; the card's own view says all of them), and what it is doing now (what the Director sees on the board without
    opening the card)."""

    card: CardView
    title_provisional: bool = False  # its title is the first line of its brief, until the first `renamed` line
    activity: CardActivity
    awaited: list[DecisionView] = []
    held: list[HeldView] = []  # the decisions asked and not receivable, with why: what `CardDetail.held` says of the same card
    waiting: list[WaitingLine] = []
    answered: list[AnswerReceipt] = []  # the answers told to whoever asked, not yet shown for long enough after their resumption
    outcome: str = ""  # at an end state: "success" or "failure"; "": in progress
    out: int = 0  # how many of its figures are out of their range: `CardDetail.signal.out`, counted by the same function


class AwaitingCard(View):
    """A card that waits for the Director: `word`, `asks` (an answer), `awaits` (a verdict) or `failed` (its handler's run was
    stopped for a tool it lacks: `why` says which; no other failure is listed), since when (its activity's), and whether it is late."""

    card: CardView
    word: str
    since: str
    late: bool = False
    why: str = ""
    waiting: list[WaitingLine] = []  # what the Director may answer on it (`PlacedCard.waiting`), with its author and its whole text


class AnsweredCard(View):
    """An answer of the Director's that is being taken up, with its card (`AwaitingCards.answered`)."""

    card: CardView
    receipt: AnswerReceipt


class AwaitingBoard(View):
    """What waits for the Director on one board, counted once by the brick: how many cards in all (`total`), of which `asks` (an answer),
    `awaits` (a verdict) and `failed` (a missing tool), and the card that has awaited a verdict longest (`verdict`, 0: none), where the
    board's header leads."""

    board: str
    total: int
    asks: int = 0
    awaits: int = 0
    failed: int = 0
    verdict: int = 0


class AwaitingCards(View):
    """The cards that wait for the Director on every board (or on the one asked): those that ask an answer, then those that await a
    verdict, the longest wait first in each, then those whose handler was stopped for a missing tool; and `boards`, each board that
    has some with its tally (`AwaitingBoard`), by id: what the sidebar, a board's header and a card's page count, the same figure."""

    cards: list[AwaitingCard]
    boards: dict[str, AwaitingBoard] = {}
    answered: list[
        AnsweredCard
    ] = []  # the answers he gave that are not yet taken up, or only just (`PlacedCard.answered`), the latest first


WaitReason = Literal["asks", "awaits", "capacity", "start", "state", "paused", "barrier"]


class WaitingCard(View):
    """A card of a board that waits, and why (`reason`): `asks` it asks the Director an answer, `awaits` it awaits his verdict (and `late`
    when it has waited as long as its board's threshold: the card's `activity.late`), `capacity` its board is full, `start` its handler will be started by the
    next pass, `state` its state is full, `paused` its board or its state is paused, `barrier` a barrier of Session holds its handler
    (or a message waits). `rank`: its place in the line it queues in, from 1 (0: it is in none), `since`: since when it waits."""

    card: int
    title: str
    reason: WaitReason
    rank: int = 0
    since: str = ""
    late: bool = False


class WaitingCards(View):
    """What waits on a board, whatever the reason: what waits for the Director first (`asks`, then `awaits`, the longest wait first),
    then what the machine holds, those of its board's queue first, by rank, then the others, the oldest first. `paused`: the board is
    paused, so the cards that wait for the Director are not listed, as `awaiting` leaves them out."""

    board: str
    cards: list[WaitingCard]
    paused: bool = False


class TypePoint(View):
    """One card of a type's history: the `card`, its `value` (dollars for a cost, seconds for a lead) and its `side` against the figure's
    range, `above` or `below` it ("": the figure has no range). A value that meets a target exactly is `below`."""

    card: int
    value: float
    side: Literal["above", "below", ""] = ""
    out: bool = (
        False  # the brick's word: the point is out of the range (a target, or the usual range on the side the board watches), either side
    )
    latest: bool = False  # the brick's word: the card is the type's latest of its history (the one a screen sets forward)


class TypeFigure(View):
    """A type's cost or lead over its history, the last 30 cards that ended (the lead: those that succeeded): the `median` of their
    `points`, oldest first, None without any, and the range Cycle reads them against. `kind` `target` is a fixed target (`high`, no
    `low`, `n` 0); `usual` is the range Cycle learns from these points (`low` and `high` None under `USUAL_MIN` values, `n` the values it has);
    "" is a figure the board does not follow (no bounds, no side). A target wins over a usual range."""

    median: float | None = None
    low: float | None = None
    high: float | None = None
    n: int = 0
    kind: Literal["usual", "target", ""] = ""
    short: bool = False  # a tracked figure with too little history for a range (`kind` usual, no bound): a screen says « histoire insuffisante (n/need) »
    need: int = USUAL_MIN  # the values a usual range asks
    count: int = 0  # the points of the history
    points: list[TypePoint] = []


class TypeStats(View):
    """A card type of a board, its figures: `cards` that ended among its last 30, and `cost` and `lead`, each the history of its last 30 cards
    that ended with the range it is read against (the `median`, the `target` or usual range, a `side` per point): the board's stats page
    draws them and compares nothing."""

    type: str
    label: str
    cards: int
    cost: TypeFigure = TypeFigure()
    lead: TypeFigure = TypeFigure()


class StateStays(View):
    """The stays in one state of a board over its last 30 days (ADR 0078, D11): the `entries` that a move closed, `returns` of them into
    a state the card had been in; the median and the p90 of their net time (`net_median_s`, `net_p90_s`: work and system, the Director's
    wait and the pause left out), the median net time of the 30 days before (`net_median_before_s`), the median raw time
    (`raw_median_s`) and `wait_share`, the share of the raw time the Director was awaited or the card put aside; the state's `target_s`
    and the entries above it (`over`); `net_change_s`, the median net time less the one before, and `change` (`same` under 30 s, else `up` or
    `down`); `p90_over`, the p90 above the target (its gap). None where nothing draws it, `over` and `p90_over` too when the state has no target."""

    state: str
    label: str
    entries: int
    returns: int
    net_median_s: int | None = None
    net_p90_s: int | None = None
    net_median_before_s: int | None = None
    raw_median_s: int | None = None
    wait_share: float | None = None
    target_s: int | None = None
    over: int | None = None
    net_change_s: int | None = None
    change: Literal["same", "up", "down"] | None = None
    p90_over: bool | None = None

    @classmethod
    def of(cls, x: st.Stay, label: str) -> StateStays:
        return cls(
            state=x.state,
            label=label,
            entries=x.entries,
            returns=x.returns,
            net_median_s=x.net_median,
            net_p90_s=x.net_p90,
            net_median_before_s=x.net_median_before,
            raw_median_s=x.raw_median,
            wait_share=x.wait_share,
            target_s=x.target,
            over=x.over,
            net_change_s=x.net_change_s,
            change=x.change,  # type: ignore[arg-type]
            p90_over=x.p90_over,
        )


class ColumnDrain(View):
    """The time a column would take to empty (card 175, ADR 0078 D11): its `cards` (not archived, no parent card), its `exits` over the
    last 30 days, the `median` of the active time of those passes (the work of its sessions, not the wait for the Director or a place),
    the `places` where cards work at once, and `seconds`, the cards times the median over the places, None under 5 exits (0 for an
    empty column). A floor, not a forecast."""

    column: str
    cards: int
    exits: int
    places: int
    median: int | None = None
    seconds: int | None = None

    @classmethod
    def of(cls, x: st.Drain) -> ColumnDrain:
        return cls(column=x.column, cards=x.cards, exits=x.exits, places=x.places, median=x.median, seconds=x.seconds)


class BoardStays(View):
    """The stays of a board, state by state, over the window [`since`, `until`), the 30 days before the read: every state that is not an
    end, in the board's order. `board_name`: what a person reads of the board."""

    board: str
    board_name: str
    since: str
    until: str
    states: list[StateStays]
    drains: list[ColumnDrain] = []  # one per column that declares `drain`, in the board's order


class BoardStats(View):
    """What a board has cost and delivered, from its cards' sessions' runs and its journal's stamps: `cost_24h_usd`, `cost_7d_usd`,
    `cost_usd` (for ever) the cost of the runs started within each window; `budget_per_card_usd` the mean cost of a card that ended;
    `delivery_median_s` the median seconds from a card's birth to its success, the Director's wait included, and `failure_rate` the
    share of cards that ended in failure, both over the last 30 days; `delivered`, `failed`, `running` the cards by outcome. None:
    nothing to draw it from. `by_type`: every type, in the board's order, each with its figures."""

    board: str
    cost_24h_usd: float
    cost_7d_usd: float
    cost_usd: float
    budget_per_card_usd: float | None = None
    delivery_median_s: int | None = None
    failure_rate: float | None = None
    delivered: int
    failed: int
    running: int
    by_type: list[TypeStats] = []

    @classmethod
    def of(cls, board: str, t: st.Tally, by_type: list[TypeStats] | None = None) -> BoardStats:
        return cls(
            board=board,
            cost_24h_usd=t.cost_24h,
            cost_7d_usd=t.cost_7d,
            cost_usd=t.cost,
            budget_per_card_usd=t.budget_per_card,
            delivery_median_s=t.delivery_median,
            failure_rate=t.failure_rate,
            delivered=t.delivered,
            failed=t.failed,
            running=t.running,
            by_type=by_type or [],
        )


class DeliveredTheme(View):
    """A cluster of the delivered (ADR 0111): a theme (`""`: no theme) and how many delivered cards carry it."""

    theme: str
    cards: int


class DeliveredCard(View):
    """A delivered card as the board's Delivered reads it: its theme, its type and the state it ended in (each with its label),
    `delivered_at` when it reached it, `parent` its mother (0: none) and `asked_from` where it was asked from (empty: none)."""

    id: int
    title: str
    theme: str
    type: str
    type_label: str
    state: str
    state_label: str
    delivered_at: str
    archived: bool
    parent: int = 0
    asked_from: str = ""


class DeliveredParent(View):
    """A mother of delivered cards that is not delivered herself: her `outcome` is `failure` when her board closed her, empty while
    she is under way."""

    id: int
    title: str
    state_label: str
    outcome: str


class BoardDelivered(View):
    """What a board has delivered (`Cards.delivered`): its delivered cards (`cards`, the latest delivery first, `total` of them), the
    `themes` they fall in (the largest first, no theme last) and the mothers of those cards that are not delivered (`parents`)."""

    board: str
    board_name: str
    total: int
    themes: list[DeliveredTheme]
    cards: list[DeliveredCard]
    parents: list[DeliveredParent]


class BoardReleases(View):
    """The release of each delivered card of a board (`Cards.releases`, ADR 0111): the `tags` of its repository, oldest first, and for each
    delivered card (by number) the first tag that holds the merge commit of its pull request (the latest of its pull requests), `unreleased`
    when it is merged and no tag holds it yet, empty when it has no merged pull request in the board's default repository. Read outside the
    ledger, on demand: `answered` is False when GitHub or the clone did not say, and the cards are then all empty. `read_at`: when."""

    board: str
    tags: list[str]
    cards: dict[int, str]
    answered: bool
    read_at: str


class BoardLine(View):
    """A working board on one line (card 205): `awaiting` the cards that wait for the Director (the rule of `awaiting`, none on a paused
    board), `running` those at work (`running`, `handed`), `queued` those the machine holds (`queued`, `unstarted`), `failed` those whose
    handler failed and no tool is missing (that one is the Director's: `awaiting`), `delivered_7d` the cards that reached a success state
    within 7 days, archived ones too. `paused`: the board is. `problem`: why its definition no longer reads, and then no figure."""

    board: str
    board_name: str
    awaiting: int = 0
    running: int = 0
    queued: int = 0
    failed: int = 0
    delivered_7d: int = 0
    paused: bool = False
    problem: str = ""


class BoardLines(View):
    """A line for each working board, a post's board and the instance's own having none (`Cards.lines`): what the console's Home reads in one call."""

    boards: list[BoardLine] = []


class CardProgress(View):
    """How far a card has come, read for a brick above that follows it (`Cards.progress`), computed and never kept: its state, its column on
    its board, its activity word (empty: archived, or on a board that no longer reads), its outcome (`success` or `failure` at an end
    state of its board, empty in progress), whether it is archived, the issue it was armed from (empty: none) and, for a parent card, how
    many of its sub-cards not archived ended well (`sub_done`), ended badly (`sub_failed`) and how many there are (`sub_total`)."""

    id: int
    state: str
    column: str = ""
    word: str = ""
    outcome: str = ""
    archived: bool = False
    issue: str = ""
    sub_done: int = 0
    sub_failed: int = 0
    sub_total: int = 0


class CardCounts(View):
    """How many cards not archived each board has, by state (`{board: {state: count}}`), and how many of them await the Director (`awaiting`, a board with none or paused
    absent): what the console's sidebar draws."""

    boards: dict[str, dict[str, int]]
    awaiting: dict[str, int]


class CardsAtState(View):
    """A state of the board, in its column, and the cards at it, in its state's sort (newest first when it declares none)."""

    state: str
    label: str
    start: bool = False
    fold: bool = False  # its board shows its cards folded to a line by default
    cards: list[PlacedCard]  # the cards at it that are not grouped (`SplitGroup`)
    grouped: int = 0  # the sub-cards at it drawn in a group of their column, all the split's, whatever is searched or read
    end: str = ""  # how a card finishes there ("success" or "failure"), empty if it is not an end state: its `cards` are then the first of its order
    total: int = (
        0  # the cards at it not archived under the same search and agent: an end state's `cards` may be fewer, the others' are all there
    )
    lots: dict[str, int] = {}  # an end state's `total` by lot (`""`: none), under the same search, agent and lot; empty elsewhere


class SplitGroup(View):
    """The sub-cards of one split that a column shows together (ADR 0069): the parent card's number (`parent`), how many of the split's sub-cards
    stand in the column (`here`, all of them, whatever is searched or read) and those of them read (`cards`, newest first). A sub-card is
    in its group and not among its state's `cards`: never twice."""

    parent: int
    here: int
    cards: list[PlacedCard]


class CardColumn(View):
    id: str
    label: str
    states: list[CardsAtState]
    count: int = 0  # the cards at its states (the `total` of each), grouped or not, the parent cards standing here among them
    groups: list[SplitGroup] = []  # the splits drawn here, by parent card's number
    drain: bool = False  # its board asks for its drain (`BoardStays.drains`, card 175)


class TurnsView(View):
    """A board's capacity held against its cards (what its page shows): the capacity (0: no limit), the cards at work (by number, the
    one that awaits the Director keeps its place) and those that wait their turn (by number, the next to start first). A board
    that is `paused` (ADR 0048) starts none of them: they all queue, its capacity as it was."""

    capacity: int = 0
    active: list[int] = []
    queue: list[int] = []
    paused: bool = False


class Released(View):
    """What the engine's pass did for the cards in line: the cards it started, by number."""

    started: list[int] = []


class OpenedCard(View):
    """The newest card a routine opened: its number, when it was opened, and whether it still works (neither archived nor at an end state)."""

    card: int
    at: str
    live: bool = False


class RoutineCards(View):
    """What a board's routines read of its cards (`Cards.routined`): the places its cards hold or wait for, how many cards live on it
    (`live`: neither at an end state nor archived, those at rest or set aside and sub-cards included), and each routine's newest card."""

    board: str
    taken: int = 0
    live: int = 0
    last: dict[str, OpenedCard] = {}


class SignalCard(View):
    """A card alive as Board's stewards read it (`Cards.signals`): its number, its title, the state it is in and since when."""

    id: int
    title: str
    state: str = ""
    state_at: str = ""
    type: str = ""
    archived: bool = False  # only among the cards asked with `archived`
    clamped: bool = False  # it stands at this entry because her sub-cards brought it back there (card 573): no stage steward is told of it


class Stop(View):
    """A live card a task steward may be told of (`BoardSignals.stops`, ADR 0046): the stamp its signal is keyed by (`since`: the stamp it stands still
    since, or its journal's last line when it is `silent`), the instant it is due (`at`), and whom it waits for and what (`waits_for`, `waits_on`)."""

    card: int
    since: str
    at: str
    silent: bool = False
    waits_for: str = ""
    waits_on: str = ""


class SignalGap(View):
    """A figure of a live card read against its board's target (`BoardSignals.gaps`, ADR 0078): the `measure` (`cost`, `lead`, `stay`), the `state` it
    is read in (`stay`), its `value` and its `target`, in dollars for a cost and in seconds for the others, and whether it is `over`."""

    card: int
    measure: str
    state: str = ""
    value: float
    target: float
    over: bool


class BoardSignals(View):
    """What Board reads of a board's cards to run its stewards (`Cards.signals`, ADR 0065, D2): the cards not archived (those at an end state too), the
    ones put aside (`aside`: told nothing), and what was asked for besides: the states some of them went through, the last their own (`entered`,
    the cards asked for), the cards stalled or silent (`stops`, and which of the live ones ask the Director: `asking`) and the figures of the live cards read against their targets (`gaps`; the cards put
    aside are left out of both, and a board without targets reads none). It grows by fields."""

    cards: list[SignalCard] = []
    aside: list[int] = []
    entered: dict[int, list[str]] = {}
    stops: list[Stop] = []
    asking: list[int] = []  # with `stops`: the live cards whose activity is `asks`, a question of the Director's open on them
    gaps: list[SignalGap] = []


class CardsOnBoard(View):
    """A board's cards in its columns, each at its state; `strays`: those at a state the board does not declare (or none); `turns`: who
    works and who waits for a place, among the cards read; `splits`: the splits drawn on it (ADR 0069), by parent card's number: those
    whose parent card is neither archived nor at an end state and one of whose sub-cards is among the cards read, counted on all their
    sub-cards."""

    board: str
    columns: list[CardColumn]
    strays: list[PlacedCard] = []
    splits: list[CardSplit] = []
    total: int = 0
    open: int = 0  # the cards not archived at a state that is not an end of the board, whatever is searched (`total` follows the search)
    turns: TurnsView = TurnsView()  # its capacity held against its cards: who works, who waits
    state_lines: dict[str, StateLineView] = {}  # its states' capacities held against the cards at them, for the states with a limit


class StateLineView(View):
    """A board's capacity for one of its states held against the cards at it (what its page shows): the capacity, the cards that have
    a place (by number) and those in line (by number, the next to be placed first)."""

    capacity: int = 0
    placed: list[int] = []
    queue: list[int] = []
    paused: bool = False  # it is paused: no card is placed at it that was not there when it was paused


class TimeSplit(View):
    """A span of time in five parts, in seconds, which add up to it: the work (a run of the card's sessions going, that session not
    blocked by its own foreground job), the execution of its jobs (`job_run`), their wait in the queue (`job_queued`, not the wait for a
    place on the board), the Director's wait (a decision only he takes awaited), the system (the rest). Each instant is in the first that
    applies: wait, work, job_run, job_queued, system."""

    work_s: int = 0
    job_run_s: int = 0
    job_queued_s: int = 0
    wait_s: int = 0
    system_s: int = 0

    @classmethod
    def of(cls, x: tl.Split) -> TimeSplit:
        return cls(work_s=x.work, job_run_s=x.job_run, job_queued_s=x.job_queued, wait_s=x.wait, system_s=x.system)


class TimeLead(TimeSplit):
    """The time of a card's delay, from its birth to its success (to now while it goes on): the five parts, `jobs_s` the jobs' two parts
    together (run and queue), and the delay they add up to (`total_s`: work, jobs, wait and system), the one total a screen shows."""

    jobs_s: int = 0
    total_s: int = 0

    @classmethod
    def lead(cls, x: tl.Split) -> TimeLead:
        return cls(
            work_s=x.work,
            job_run_s=x.job_run,
            job_queued_s=x.job_queued,
            wait_s=x.wait,
            system_s=x.system,
            jobs_s=x.job_run + x.job_queued,
            total_s=x.total,
        )


class TimelineRow(View):
    """What happened in a phase of a card's timeline: a line of its journal (`kind`, `text` and the label of a kind its type declares,
    who signed it), a run of one of its sessions (`kind` "run": the session, the run's number, its status), or a Director's wait (`kind`
    "wait": the decisions awaited, in `text`), or a job of the queue (`kind` "job": its number in `job`, its command cut in `text`, its
    `status`, its return `code`). `seconds`: a run's or a wait's length, a job's execution; `queued_s`: a job's wait in line (the two
    are never added); `open`: a run still going, a wait not answered, a job that lives; `friction`: a run failed or lost, a wait over 20
    minutes, a decision whose option is not green, a job that failed, was cut for its delay or its memory, or was lost; `long_queue`: a
    job that waited over 20 minutes in line; `detached`: a job asked with `--detach`."""

    at: str
    kind: str
    text: str = ""
    label: str = ""
    actor: str = ""
    actor_name: str = ""
    session: str = ""
    session_name: str = ""
    run: int = 0
    status: str = ""
    seconds: int = 0
    cost_usd: float | None = None
    open: bool = False
    friction: bool = False
    job: int = 0
    code: int | None = None
    queued_s: int = 0
    long_queue: bool = False
    detached: bool = False  # a job asked with `--detach`: it blocks no session; the others block the one that asked them

    @classmethod
    def of(cls, r: tl.Row, kinds: Mapping[str, str], names: Mapping[str, str]) -> TimelineRow:
        if r.job is not None:
            j = r.job
            status = j.ending or ("running" if running(j) else "queued")
            return cls(
                at=r.at, kind="job", job=j.id, text=clipped(j.command), status=status, code=j.code, queued_s=r.queued, seconds=r.seconds,
                open=not j.ending, friction=r.friction, long_queue=r.long_queue, detached=j.detached,
            )  # fmt: skip
        if r.run is not None:
            x = r.run
            return cls(
                at=r.at, kind="run", session=x.session, session_name=x.name, run=x.n, status=x.status, seconds=r.seconds,
                cost_usd=x.cost, open=x.end is None, friction=r.friction,
            )  # fmt: skip
        if r.wait is not None:
            w = r.wait
            return cls(at=r.at, kind="wait", text=", ".join(w.decisions), seconds=r.seconds, open=w.open, friction=r.friction)
        assert r.entry is not None
        e = r.entry
        return cls(
            at=r.at, kind=e.kind, text=e.text, label=kinds.get(e.kind, ""), actor=key(e.actor), actor_name=shown(e.actor, names),
            friction=r.friction,
        )  # fmt: skip


class TimelinePhase(View):
    """A state the card went through: its label on its board (its word when the board no longer declares it; empty `state`: before its
    first state), when it entered it and left it (`open`: it is there now), who moved it there, its time in five parts, what its runs
    cost there, and what happened there, in time."""

    state: str
    label: str
    start: str
    end: str
    open: bool = False
    after: bool = False  # it began at or after the card's entry into its end: its time is counted in `after_s`
    by: str = ""
    by_name: str = ""
    total_s: int
    split: TimeSplit
    cost_usd: float = 0.0
    rows: list[TimelineRow] = []


class TimelineFriction(View):
    """A kind of friction and how many times the card met it: `failed` runs, `long_wait`s of the Director, decisions `not_green`."""

    kind: tl.FrictionKind
    count: int


class Timeline(View):
    """A card's journal told as time (`timeline`): from its first line to its end (now while it goes on, `live`; else when it was
    archived), its time in five parts, its delay in the same parts (`lead`: to its success, not to its end), what its sessions' runs cost, how long the Director has been awaited now (`waiting_s`, 0: he is
    not), its friction, and its phases, one per state it went through, in order."""

    card: int
    start: str
    end: str
    live: bool
    total_s: int  # to its entry into its end (to now under way)
    after_s: int = 0  # what follows that entry (post-mortem, clean-up), outside `total_s`
    split: TimeSplit
    lead: TimeLead | None = None  # the delay, from its birth to its entry into its end (to now under way); none when it failed
    lead_why: Literal["", "failed"] = ""  # why there is no `lead`, when the timeline knows: the card failed, it has no delay
    cost_usd: float = 0.0
    waiting_s: int = 0
    friction: list[TimelineFriction] = []
    runs: int = 0  # the runs of the sessions that worked for it, and how many sessions they were of
    sessions: int = 0
    interventions: int = 0  # the Director's lines of its journal on its work
    phases: list[TimelinePhase] = []

    @classmethod
    def of(cls, card: int, t: tl.Timeline, states: Mapping[str, str], kinds: Mapping[str, str], names: Mapping[str, str]) -> Timeline:
        """`states`: the labels of its board's states; `kinds`: those of the kinds its type declares; `names`: the sessions' names."""
        return cls(
            card=card,
            start=t.start,
            end=t.end,
            live=t.live,
            total_s=t.split.total,
            after_s=t.after,
            split=TimeSplit.of(t.split),
            lead=TimeLead.lead(t.lead) if t.lead else None,
            lead_why="" if t.lead else "failed",
            cost_usd=t.cost,
            waiting_s=t.waiting,
            friction=[TimelineFriction(kind=k, count=n) for k, n in t.friction.items()],
            runs=t.runs,
            sessions=t.sessions,
            interventions=t.interventions,
            phases=[
                TimelinePhase(
                    state=p.state,
                    label=states.get(p.state, p.state),
                    start=p.start,
                    end=p.end,
                    open=p.open,
                    after=p.after,
                    by=key(p.moved.actor) if p.moved else "",
                    by_name=shown(p.moved.actor, names) if p.moved else "",
                    total_s=p.split.total,
                    split=TimeSplit.of(p.split),
                    cost_usd=p.cost,
                    rows=[TimelineRow.of(r, kinds, names) for r in p.rows],
                )
                for p in t.phases
            ],
        )


class CostPart(View):
    """What an agent cost a card in one part (`handler`, `delegation`, or `direct`: a session given to the card by hand, no agent):
    how many assignments of it, and their cost with their sub-sessions' (USD)."""

    part: Part
    agent: str
    count: int
    cost_usd: float


class CostModel(View):
    """What a model cost a card (USD), and its family (opus, sonnet, haiku, other). `estimated`: a run did not say which model served it,
    so the model its session asked for stands in."""

    model: str
    family: str
    cost_usd: float
    estimated: bool = False


class CostFamily(View):
    family: str
    cost_usd: float
    estimated: bool = False


class CostPhase(View):
    """What the runs cost in a state the card went through, as its timeline spreads them (`state` empty: before its first state)."""

    state: str
    label: str
    cost_usd: float


class CardCost(View):
    """What a card cost (USD) and how it splits, three ways that each add up to `total_usd` (the handler and the delegations below it,
    the sessions given to the card by hand: the stewards of its board are not imputed to it): by who worked (`parts`: one line per
    agent, delegations to each agent delegated to apart), by model (`models`, and `families` of them), and by phase of its timeline."""

    card: int
    total_usd: float
    parts: list[CostPart]
    models: list[CostModel]
    families: list[CostFamily]
    phases: list[CostPhase]


class RelationRun(View):
    """A run of one of a party's sessions. `by`: who set it off, the sender of the first message this run read (`by_name`, its name)."""

    session: str
    n: int
    status: str
    started_at: str
    ended_at: str | None = None
    by: str = ""
    by_name: str = ""


class RelationState(View):
    """A party's state from `at` on: a step function, in order, of which the last one is now."""

    at: str
    state: Literal["running", "idle", "done", "failed", "archived"]


class RelationArtifact(View):
    """What a party deposited of one type: its `label` (the board's word), the `version` of its last deposit (the one the type's tab
    shows) and the ids of its `deposit` messages, in time."""

    type: str
    label: str
    version: int
    deposits: list[str]


class RelationMission(View):
    """One mission of a party, an assignment (nested in `RelationParty.missions`, not exported): its key and name, the title of its newest session
    (empty if none), its sessions (ids), when it was born and its own states, the same step function as the party's."""

    key: str
    name: str
    title: str = ""
    sessions: list[str] = []
    first_at: str = ""
    states: list[RelationState] = []


class RelationParty(View):
    """Who took part in a card: the Director, an agent under one parent (ADR 0089: its missions, the assignments of the card, and their sessions, one party; the handler at depth 0, a delegation at depth 1, 2…), or another (the engine, a session of no card). `key`:
    `director`, the key of the party's oldest mission (`assignment:<id>`), `engine:…`, or a session's id; `owner`: the key of the
    parent party, `card:<n>` for the card's own; `entered`: its rank among the delegations by first exchange (1, 2…; 0 for the others);
    `missions`: its assignments, the oldest first; `cost_usd`: what its own sessions cost, with their sub-sessions', not their delegates' (those are parties); `also`: the keys of the other parties of the same agent, under other parents.
    A `steward` is a steward of the card's board (of a state, of a task, the archivist) that exchanged with a party of the card: its `post` (`stage:<state>` or `watch`) and `post_name` (the state's label, empty for `watch`), its `runs` and `states` those of its work on THIS card, its `cost_usd` those of its card runs that served only the card, and `board_runs` the card runs counted apart (shared with
    the board's other work, or unpriced): the cost is then a floor. Its cost is out of the card's cost: the missions add up to it, not the stewards."""

    key: str
    name: str
    kind: Literal["director", "assignment", "steward", "other"]
    agent: str = ""
    role: str = ""
    persona: str = ""
    has_face: bool = False
    owner: str = ""
    owner_name: str = ""
    depth: int = 0
    entered: int = 0
    first_at: str = ""
    sessions: int = 0
    cost_usd: float = 0.0
    runs: list[RelationRun] = []
    states: list[RelationState] = []
    artifacts: list[RelationArtifact] = []
    missions: list[RelationMission] = []
    also: list[str] = []
    post: str = ""
    post_name: str = ""
    board_runs: int = 0  # runs counted apart: shared or unpriced (not `CardInstruments`'s: shared only)


class RelationMessage(View):
    """What one party said to another: a message (`m<id>`) or a line of the card's journal (`j<place>`) signed by a party's session,
    which goes to the Director; a line that deposits an artifact is a `deposit` (its `artifact`, the type, and its `version`). `preamble` is the brief its start put first, shown apart from `text`; `delivered_at` and `run` say when,
    and by which run of `to`, it was read."""

    id: str
    at: str
    kind: Literal["message", "journal", "deposit"]
    artifact: str = ""
    version: int = 0
    sender: str
    sender_name: str
    to: str
    to_name: str
    preamble: str = ""
    text: str
    label: str = ""
    delivered_at: str | None = None
    run: int | None = None
    lateral: bool = False  # a message a mission of the card sent beyond its parent party and its delegates (never a line or a deposit)


class RelationExchange(View):
    """What two parties said to each other, in order, word for word: `a` is the one above (the Director, the owner), `down` counts what
    went from `a` to `b`, `up` what came back."""

    a: str
    a_name: str
    b: str
    b_name: str
    messages: list[str]
    down: int
    up: int
    first_at: str
    last_at: str
    lateral: int = 0  # how many of its messages are `lateral`


class DelegationStep(View):
    """The last thing a delegation at work did: its `kind` (`say`, `tool`), the `line` one would write for it ("Read docs/GLOSSARY.md", or what it said)
    and the time `at` of the event, empty when its harness gives none."""

    kind: str
    line: str
    at: str = ""


class CardDelegation(View):
    """A delegation of the card that the block at the end of its conversation shows (`Cards.delegations`): who it is (`key`, `name`, `agent`,
    its `persona` and `title`), at which `depth` (1: given by the handler; 2…: by the delegation `by`, named `by_name`), its last `session`
    and `run` (its number), its `state` (`running`, `done`, `failed`), when the run began (`since`) and ended (`ended_at`, none while it goes),
    what it cost, what it was asked (`ask`) and its last sentence (`said`), or why it failed (`failure`), and whom it `waits` for."""

    key: str
    name: str
    agent: str
    persona: str = ""
    title: str = ""
    has_face: bool = False
    depth: int
    by: str
    by_name: str
    session: str
    run: int
    state: Literal["running", "done", "failed"]
    since: str
    ended_at: str | None = None
    cost_usd: float = 0.0
    ask: str = ""
    said: str = ""
    failure: str = ""
    step: DelegationStep | None = None
    resumed: Literal["quota", "sleep", ""] = (
        ""  # why its run was cut and it is resumed (held, or running again after): `quota`, `sleep`; empty when none
    )
    waits: str = ""  # the name of the delegation of its own it waits for: itself over, one it gave that has not failed; empty otherwise


class CardDelegations(View):
    """The delegations of a card that are shown now, in the order they were given (`card.delegations`)."""

    card: int
    delegations: list[CardDelegation]


class CardRelations(View):
    """Who worked on a card, with whom, and what they said, from the registry alone. `parties`: the Director, the card's own
    assignments, the delegations by entry, the stewards of its board that exchanged with them, then the others; `messages` in time; `exchanges` by first message. `root`: its handler's
    assignment ("" when it has none)."""

    card: int
    start: str
    end: str
    live: bool
    root: str = ""
    root_name: str = ""
    parties: list[RelationParty]
    messages: list[RelationMessage]
    exchanges: list[RelationExchange]


class CardToolCall(View):
    """One call of a tool: when its run began (`at`), its session and run number, its line, whether it went well; for `Bash`, the
    command it ran (`command`: the first simple command of the line)."""

    at: str
    session: str
    run: int
    arg: str = ""
    ok: bool = True
    command: str = ""


class CardToolCount(View):
    name: str
    uses: int


class CardTool(View):
    """A tool a party used on the card: its uses, its calls; `Bash` also counts its commands, most used first."""

    name: str
    uses: int
    commands: list[CardToolCount] = []
    calls: list[CardToolCall] = []


class CardSkill(View):
    """A skill a party activated: its uses, and the start of each run that activated it."""

    name: str
    uses: int
    at: list[str] = []


class CardConnector(View):
    """An MCP server a party had or used on the card: the status its latest `init` gave it (empty: seen only in calls), its calls
    (a call of a server is no tool's), and its tools with their calls, the most used first. `failing`: failed or needs-auth."""

    name: str
    status: str
    calls: int
    failing: bool = False
    tools: list[CardTool] = []


class CardInstruments(View):
    """The tools, skills and connectors one party used on the card, added up over its sessions (`Cards.instruments`), most used first.
    `readable` is false when a trace of one of its sessions did not read: the rest is given all the same."""

    card: int
    party: str
    party_name: str
    readable: bool = True
    tools: list[CardTool] = []
    skills: list[CardSkill] = []
    connectors: list[CardConnector] = []
    mcp: Literal["used", "unused", "none", "unreadable"] = "none"  # some call | servers but no call | no server | not known
    mcp_timed: bool = True  # every MCP call carries its own stamp (true when there is none)
    board_runs: int = 0  # a steward's card runs shared with the board: not counted above (not the party's: that adds the unpriced)
    servers_of_board: bool = False  # a steward's servers: the status of its latest `init` read, said of the board


class CloneWorktree(View):
    """What is read of one worktree of a clone: `answered` False when git did not answer in it, `missing` when its folder is gone,
    `modified` the files changed (untracked ones too), `conflict` a file in conflict, `operation` a `rebase` or a `merge` under way."""

    path: str
    answered: bool = True
    missing: bool = False
    modified: int = 0
    conflict: bool = False
    operation: Literal["", "rebase", "merge"] = ""


class CloneDetached(View):
    """A worktree of a clone whose HEAD is on no branch: its path and its commit. It is listed, never drawn."""

    path: str
    commit: str


class CloneBranch(View):
    """A branch of a clone (`CloneTree`): its `side` (`work`: its card is open or has a live session, or it has a worktree and no card, or it is the root's; `spent`,
    *à nettoyer* (card 554): it has a worktree and a finished card with no live session; `rest`: none of them), whether it is the one checked out at
    the clone's root, its commits ahead of (`ahead`) and behind (`behind`) the trunk, the remote branch it follows (`upstream`, empty for
    none; `gone`: deleted there; `unpushed`: its commits not there) and its last commit."""

    name: str
    side: Literal["work", "spent", "rest"]
    current: bool = False
    stays: Literal["", "undelivered"] = (
        ""  # spent only: why its worktree is kept (the card was closed without delivery), empty when it may go
    )
    commit: str = ""
    subject: str = ""
    committed_at: str = ""
    ahead: int = 0
    behind: int = 0
    upstream: str = ""
    gone: bool = False
    unpushed: int = 0
    worktree: str = ""
    state: CloneWorktree | None = None  # what is read of that worktree; None when it has none or the branch is not drawn
    card: int = 0  # the card tied to the branch (its declared head, else the prefix `card-<n>`), 0 for none
    card_title: str = ""
    pull_url: str = ""  # the pull request deposited on that card, empty for none
    sessions: list[SessionView] = []  # the live sessions of an open card: its handler's and its delegations' (held, starting, running)
    own: bool = False  # its upstream is the branch of its own name on origin: `unpushed` is then read against its pull request, else it means nothing
    armable: ArmablePull | None = None  # off circuit only: the open pull request whose head is this branch, with what arming it would meet


class CloneTree(View):
    """The shape of the clone of a board's repository (`Cards.clone`), read from its refs and never fetched. `state`: `absent` (the board has
    no repository), `missing` (its clone is not there), `mute` (git did not answer), `read`. `trunk` is the default branch (`trunk_from`:
    `origin`, or `head`: the branch of the root, the clone has no `origin/HEAD`). `branches`: the ones drawn, in the order of the
    drawing (at most 15); `others`: the rest; `off`: the branches **off circuit** (a worktree, no card, a remote branch still there, work in advance),
    all of them, the ones with a pull request first, then the newest, in neither of the other two lists. `at_work`, `len(off)`, `at_spent` and `at_rest`
    count every branch once. `pulls_why`: why GitHub did not give the pull requests of `off`, empty when it did or none was asked. `alert`: the clone asks for a look (git is `mute`, or a
    worktree read, the root's or a drawn branch's, is `missing`, in `conflict` or in the middle of an `operation`), computed from that read."""

    board: str
    board_name: str = ""
    repository: str = ""
    repositories: list[str] = []
    path: str = ""
    state: Literal["absent", "missing", "mute", "read"]
    alert: bool = False
    trunk: str = ""
    trunk_from: str = ""
    head: str = ""
    fetched_at: str = ""
    read_at: str = ""
    branches: list[CloneBranch] = []
    others: list[CloneBranch] = []
    off: list[CloneBranch] = []
    spent: list[CloneBranch] = []  # the branches *à nettoyer*, newest first: a worktree of a finished card, none of them read nor drawn
    pulls_why: str = ""
    at_work: int = 0
    at_spent: int = 0
    at_rest: int = 0
    root: CloneWorktree | None = None  # the clone's root, read
    detached: list[CloneDetached] = []  # the worktrees on no branch


class CloneKept(View):
    """A worktree a tidy left (card 554): its `branch`, the `card` that owns it (0 for none), its `worktree` path, and `why` it stayed:
    `undelivered`, `occupied`, `missing`, `mute`, `rebase`, `merge`, `conflict`, `modified` (see `clone.stays`), `changed` (the name the
    confirmation showed is no longer to clean) or `refused` (git said no, or did not answer in time: `said` has its words)."""

    branch: str
    card: int = 0
    worktree: str = ""
    why: str
    said: str = ""


class CloneTidied(View):
    """What a tidy did (card 554): the branches whose worktree was `removed` (the branches themselves stay), the worktrees `kept` with their
    reason, and `left`, how many it did not get to before its budget ran out: ask again."""

    removed: list[str] = []
    kept: list[CloneKept] = []
    left: int = 0
