"""card: the Card brick over HTTP. Each route parses, calls `Cards`, returns its view; the director is the caller.

GET    /cards?board=&state=&q=&archived=&all=&limit=&offset=
                                                 a page of cards not archived (archived: the archived ones only; all: every card),
                                                 newest first (limit: 50, at most 200), and how many match
POST   /cards                                   {title?, brief?, board?, state?}  create (201): a title or a brief (422 for neither)
POST   /cards/arm                               {board, group?, issue, type?}  a card armed from an issue of one of its board's groups
                                                 (201); 409 ARMED, NOT_IN_GROUP, GITHUB
GET    /cards/board/{board}?query=              a board's cards not archived (those that match `query`) in its columns, each with its moves: every other state, and
                                                 why refused; `turns`: its capacity, who works and who waits for a place
GET    /cards/home?session=                      where a session belongs: its card and board, or its board (a master), or nothing
GET    /cards/board/{board}/stats                what a board has cost and delivered: the ledger alone
GET    /cards/board/{board}/waiting              what waits on a board, by reason, whatever its search: the ledger alone
GET    /cards/awaiting                           the cards not archived that await the Director, every board, the longest wait first
GET    /cards/counts                             every board's cards not archived, by state: the sidebar's bars, the ledger alone
GET    /cards/journal?card=&board=&state=&actor=&before=&limit=
                                                 BRIDGE, removed in T1b of the card 45: an alias of `GET /journal` for the console, the cards' lines only
GET    /cards/board/{board}/issues?group=       the issues of one of its groups, read on GitHub now (a read of its own, never polled),
                                                 each with the card armed from it
GET    /cards/{id}                              one card, archived or not: its journal, the sessions it owns, its moves on its board
GET    /cards/{id}/cost                         what it cost and how that splits: by who worked, by model and family, by phase; the ledger alone
GET    /cards/{id}/recap                        its last recap, a file read now (a read of its own, never polled): the archivist's words then Debussy's
                                                 figures; null when it has none
POST   /cards/{id}/prune                         the files of its earlier versions dropped, each type of artifact keeping its last (a link, and what the
                                                 Director commented, stay); 409 without a recap or on a card at work
GET    /cards/{id}/timeline                     its journal told as time: a phase per state, its time as work, wait and system
POST   /cards/{id}/title                        {title}  its title becomes `title`, one line (as at its creation); 422 if it is not, 409 if the card is archived
POST   /cards/{id}/type                         {to}  its type becomes `to`, one of its board's whose path holds its state; 409 otherwise
POST   /cards/{id}/archive                      {reason?}  out of the default lists and off its board, kept with its journal
POST   /cards/{id}/unarchive                    {reason?}  back in the lists and on its board, at its state, which may change again
POST   /cards/{id}/pause                        {reason?}  put aside: nothing started or told for it until it resumes; 409 on an archived card
POST   /cards/{id}/resume                       back at work: its orchestrator told what was kept, in one message; 409 on an archived card
POST   /cards/{id}/decisions                    {decision, option, note?}  a decision its board declares, told to its orchestrator
POST   /cards/{id}/comments                     {artifact, text, validated, line?} or a list of them: comments on captures of it (a verdict is the Director's), or
                                                 on lines of a text file (line from 1; 422 COMMENT_LINE past its end, COMMENT_FORM on another form), told once
POST   /cards/{id}/review                       {path, line, side?, text} or a list of them  comments on lines of the diff of its branch, a
                                                 journal line each (all or none), told to its orchestrator in one message; 422 for a
                                                 file or line not in the diff; it moves nothing

POST   /cards/{id}/answers                      {artifact, question, option?, note?}, a list of them, or {answers, closing?}  answers to questions of a
                                                 questionnaire on it, a journal line each (all or none), told to its orchestrator in one
                                                 message, a closing word at its end; an option, a note or both: a note alone is a free answer; it moves nothing
GET    /cards/{id}/artifacts/{n}                the file of the artifact at line n of its journal, shown inline, never with the right to run a script (a prototype: its own, apart)
GET    /cards/{id}/artifacts/{n}/source         {lines}: the text of a file artifact, line by line, as a comment's line counts them
GET    /cards/{id}/links                        what GitHub says now of the links deposited on it (read on demand, never by GET /cards/{id})
POST   /cards/{id}/orchestrator                 {text}  a message to its orchestrator, started by it if it has none
POST   /cards/{id}/relaunch                     its orchestrator asked where the card is, then to go on (started if it has none)
POST   /cards/{id}/journal                      {kind, text, to?}  a line of a kind its type declares, told to its orchestrator; a kind
                                                 that answers another names the line it answers by its place (`to`), which waits"""

from __future__ import annotations

from collections.abc import Callable

from fastapi import APIRouter, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel

from debussy.artifact import ArtifactSource
from debussy.build import Debussy
from debussy.card import (
    Answer,
    Answered,
    Answers,
    Arm,
    ArmableIssues,
    Ask,
    AwaitingCards,
    BoardStats,
    CardCost,
    CardCounts,
    CardDetail,
    CardDiff,
    CardLinks,
    CardListing,
    CardsOnBoard,
    CardView,
    Comment,
    Commented,
    Decide,
    Decided,
    JournalPage,
    NewCard,
    Pruned,
    RecapView,
    ReviewComment,
    Reviewed,
    SessionHome,
    Timeline,
    WaitingCards,
    Write,
    Written,
)
from debussy.journal import JOURNAL_MAX, Line
from debussy.kernel.caller import DIRECTOR
from debussy.kernel.errors import invalid
from debussy.session import Told
from debussy_gateway.session import Upload

# A deposited file is shown, never run: opened on its own, an HTML or SVG a session wrote runs no script in the console's origin,
# where the Director's cookie is sent.
ISOLATED = {"Content-Security-Policy": "sandbox; default-src 'none'", "X-Content-Type-Options": "nosniff"}

# A prototype runs its own script, and only that: in an opaque origin (never `allow-same-origin`: it would read the Director's cookie
# and call this gateway as the Director), with no network request (no fetch, no external resource or script) but what it carries (`data:` images).
PROTOTYPE = {
    "Content-Security-Policy": "sandbox allow-scripts; default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline';"
    " img-src data:; connect-src 'none'",
    "X-Content-Type-Options": "nosniff",
}


class To(BaseModel):
    to: str


class Title(BaseModel):
    title: str


class CardWhy(BaseModel):
    reason: str = ""


class CardText(BaseModel):
    text: str


class CardSay(BaseModel):
    text: str = ""  # may be empty when files go with it
    files: list[Upload] = []


class CardTalk(BaseModel):
    text: str
    conversation: str = ""
    new: bool = False


def _legacy(x: Line) -> dict[str, object]:
    """A line of the module Journal as the old read gave it (a card's): bridge, removed in T1b of the card 45."""
    return dict(  # noqa: C408
        id=x.id,
        at=x.at,
        actor=x.actor,
        actor_name=x.actor_name,
        kind=x.kind,
        text=x.text,
        card=int(x.owner.removeprefix("card:")),
        card_title=x.owner_name,
        board=x.parent.removeprefix("board:"),
        state=x.state,
        state_label=x.state_label,
        label=x.label,
        green=x.tone == "green",
        note=x.note,
        to=x.to,
    )


def router(bricks: Callable[[], Debussy]) -> APIRouter:
    r = APIRouter(prefix="/cards", tags=["cards"])

    @r.get("", response_model=CardListing)
    def list_cards(
        board: str = "",
        state: str = "",
        q: str = "",
        archived: bool = False,
        all: bool = False,
        limit: int = Query(50, ge=0, le=200),
        offset: int = Query(0, ge=0),
    ) -> CardListing:
        return bricks().cards.list(board=board, state=state, query=q, archived=None if all else archived, limit=limit, offset=offset)

    @r.post("", response_model=CardView, status_code=201)
    def create_card(body: NewCard) -> CardView:
        return bricks().cards.create(body, DIRECTOR)

    @r.post("/arm", response_model=CardView, status_code=201)
    def arm_card(body: Arm) -> CardView:
        return bricks().cards.arm(body, DIRECTOR)

    @r.get("/board/{board}", response_model=CardsOnBoard)
    def cards_on_board(board: str, query: str = "") -> CardsOnBoard:
        return bricks().cards.on_board(board, query)

    @r.get("/counts", response_model=CardCounts)
    def card_counts() -> CardCounts:
        return bricks().cards.counts()

    @r.get("/awaiting", response_model=AwaitingCards)
    def awaiting_cards() -> AwaitingCards:
        return bricks().cards.awaiting()

    @r.get("/board/{board}/stats", response_model=BoardStats)
    def board_stats(board: str) -> BoardStats:
        return bricks().cards.stats(board)

    @r.get("/board/{board}/waiting", response_model=WaitingCards)
    def waiting_cards(board: str) -> WaitingCards:
        return bricks().cards.waiting(board)

    @r.get("/journal", response_model=JournalPage)
    def card_journal(card: str = "", board: str = "", state: str = "", actor: str = "", before: int = 0, limit: int = 100) -> JournalPage:
        """BRIDGE, removed in T1b of the card 45: the console reads this still. An alias of `GET /journal` (the module Journal), the cards'
        lines only, the last `limit` of them as the old read gave them."""
        if not 0 < limit <= JOURNAL_MAX or before < 0:
            raise invalid(
                "PAGE", f"page invalide : limit compte des lignes (1 à {JOURNAL_MAX}), before en désigne une, pas {limit}, {before}"
            )
        scope = f"card:{card.strip()}" if card.strip() else f"board:{board.strip()}" if board.strip() else "*"
        journal, more = bricks().journal, True
        found: list[Line] = []
        while more and len(found) < limit:  # the module gives a day a page: older days until `limit` lines are there
            page = journal.page(scope, actor=actor, state=state, before=before)
            found = [
                *(
                    x
                    for x in page.lines
                    if x.owner.startswith("card:") and (not (card.strip() and board.strip()) or x.parent == f"board:{board.strip()}")
                ),
                *found,
            ]
            more, before = page.more and bool(page.lines), page.lines[0].id if page.lines else 0
        return JournalPage.model_validate({"lines": [_legacy(x) for x in found[-limit:]], "more": more or len(found) > limit})

    @r.get("/board/{board}/issues", response_model=ArmableIssues)
    def armable_issues(board: str, group: str = "") -> ArmableIssues:
        return bricks().cards.armable(board, group)

    @r.get("/home", response_model=SessionHome)
    def session_home(session: str) -> SessionHome:
        return bricks().cards.home(session)

    @r.get("/{id}", response_model=CardDetail)
    def get_card(id: str) -> CardDetail:
        return bricks().cards.get(id)

    @r.get("/{id}/diff", response_model=CardDiff)
    def diff(id: str) -> CardDiff:
        return bricks().cards.diff(id)

    @r.get("/{id}/timeline", response_model=Timeline)
    def card_timeline(id: str) -> Timeline:
        return bricks().cards.timeline(id)

    @r.get("/{id}/recap", response_model=RecapView | None)
    def card_recap(id: str) -> RecapView | None:
        return bricks().cards.recap_of(id)

    @r.post("/{id}/prune", response_model=Pruned)
    def card_prune(id: str) -> Pruned:
        return bricks().cards.prune(id, DIRECTOR)

    @r.get("/{id}/cost", response_model=CardCost)
    def card_cost(id: str) -> CardCost:
        return bricks().cards.cost(id)

    @r.post("/{id}/title", response_model=CardView)
    def rename_card(id: str, body: Title) -> CardView:
        return bricks().cards.rename(id, body.title, DIRECTOR)

    @r.post("/{id}/type", response_model=CardView)
    def set_card_type(id: str, body: To) -> CardView:
        return bricks().cards.set_type(id, body.to, DIRECTOR)

    @r.post("/{id}/archive", response_model=CardView)
    def archive_card(id: str, body: CardWhy | None = None) -> CardView:
        return bricks().cards.archive(id, DIRECTOR, body.reason if body else "")

    @r.post("/{id}/pause", response_model=CardView)
    def pause_card(id: str, body: CardWhy | None = None) -> CardView:
        return bricks().cards.pause(id, DIRECTOR, body.reason if body else "")

    @r.post("/{id}/resume", response_model=CardView)
    def resume_card(id: str) -> CardView:
        return bricks().cards.resume(id, DIRECTOR)

    @r.post("/{id}/unarchive", response_model=CardView)
    def unarchive_card(id: str, body: CardWhy | None = None) -> CardView:
        return bricks().cards.unarchive(id, DIRECTOR, body.reason if body else "")

    @r.post("/{id}/decisions", response_model=Decided)
    def decide_card(id: str, body: Decide) -> Decided:
        return bricks().cards.decide(id, body, DIRECTOR)

    @r.post("/{id}/demand", response_model=Written)
    def demand_card(id: str, body: Ask) -> Written:
        return bricks().cards.demand(id, body, DIRECTOR)

    @r.post("/{id}/answers", response_model=Answered)
    def answer_card(id: str, body: Answer | list[Answer] | Answers) -> Answered:
        if isinstance(body, Answers):
            return bricks().cards.answer(id, body.answers, DIRECTOR, body.closing)
        return bricks().cards.answer(id, body, DIRECTOR)

    @r.post("/{id}/comments", response_model=Commented)
    def comment_card(id: str, body: Comment | list[Comment]) -> Commented:
        return bricks().cards.comment(id, body, DIRECTOR)

    @r.post("/{id}/review", response_model=Reviewed)
    def review_card(id: str, body: ReviewComment | list[ReviewComment]) -> Reviewed:
        return bricks().cards.review(id, body, DIRECTOR)

    @r.get("/{id}/artifacts/{n}", response_class=FileResponse)
    def card_artifact(id: str, n: str) -> FileResponse:
        f = bricks().cards.artifact(id, n)
        return FileResponse(
            f.path, filename=f.name, content_disposition_type="inline", headers=PROTOTYPE if f.form == "prototype" else ISOLATED
        )

    @r.get("/{id}/artifacts/{n}/source", response_model=ArtifactSource)
    def card_artifact_source(id: str, n: str) -> ArtifactSource:
        return bricks().cards.source(id, n)

    @r.get("/{id}/links", response_model=CardLinks)
    def card_links(id: str) -> CardLinks:
        return bricks().cards.links(id)

    @r.post("/{id}/journal", response_model=Written)
    def write_card_journal(id: str, body: Write) -> Written:
        return bricks().cards.write(id, body, DIRECTOR)

    @r.post("/{id}/orchestrator", response_model=Told)
    def tell_card_orchestrator(id: str, body: CardSay) -> Told:
        return bricks().cards.tell(id, body.text, DIRECTOR, [f.attachment() for f in body.files])

    @r.post("/{id}/agents/{agent}/conversations", response_model=Told, status_code=201)
    def talk_about_card(id: str, agent: str, body: CardTalk) -> Told:
        return bricks().cards.converse(id, agent, body.text, DIRECTOR, conversation=body.conversation, new=body.new)

    @r.post("/{id}/relaunch", response_model=Told)
    def relaunch_card(id: str) -> Told:
        return bricks().cards.relaunch(id, DIRECTOR)

    return r
