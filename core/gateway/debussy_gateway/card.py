"""card: the Card brick over HTTP. Each route parses, calls `Cards`, returns its view; the director is the caller.

GET    /cards?board=&state=&q=&agent=&lot=&asked_from=&routine=&open=&paused=&archived=&all=&limit=&offset=
                                                 a page of cards not archived (archived: the archived ones only; all: every card),
                                                 newest first (limit: 50, at most 200), and how many match (agent: the cards it serves on the
                                                 board, 422 BOARD without one; lot: the cards that lot of the board carries, 422 BOARD without one; asked_from: the requests asked from that place, a key, 422 ORIGIN
                                                 for a wrong form; routine: the cards that routine of the board opened, 422 BOARD without one; open: neither archived nor at an end state of their board; paused: of
                                                 those, the ones the Director put aside)
GET    /cards/search?q=&limit=                  the cards that match `q` (a number, `99` or `#99`, words of the title or the brief; case and accents ignored), every
                                                 board: the exact number first, the archived last, `limit` of them (8, from 1 to 50; 422 beyond); no `q`: the
                                                 latest not archived; the ledger alone, never a brief (the palette's and the mentions' read)
POST   /cards                                   {title?, brief?, board?, state?, files?: [{name, data (base64)}]}  create (201): a title or a brief
                                                 (422 for neither); the files are kept with the brief and told to its handler (422 FILES past the bounds)
POST   /cards/requests                          {text?, files?, asked_from?, last?}  a request for an evolution (201 `Requested`: the card and the session of its handler,
                                                 empty while the board's capacity holds it back): a card of the instance's own board, asked from `board:<id>`,
                                                 `agent:<id>`, `card:<n>` or `instance` (the default); 409 NO_SELF_BOARD, 404 ORIGIN (an unknown place),
                                                 422 ORIGIN (a wrong form), 422 TEXT;
                                                 `last` (1 to 100, `board:<id>` alone: 422 ORIGIN): its last ended cards listed in the brief, `text`
                                                 then optional; 409 NOTHING when it ended none
POST   /cards/arm                               {board, group?, issue, type?, why?}  a card armed from an issue of one of its board's groups;
                                                 {board, pull, type?, brief?}  or from a pull request that exists (card 442), not both
                                                 (201); 409 ARMED, HELD, NOT_IN_GROUP, GITHUB, and of a routine's card (card 670:
                                                 `why` required, 422 WHY) ROUTINE_ARMS, ARMED_ONCE, ALREADY_CARDED
POST   /agents/{id}/learn                       {among?, last?}  a card of the instance's own board that makes the agent learn (201, `learning_router`);
                                                 404 UNKNOWN; 409 NOTHING, NO_SELF_BOARD, LEARNING
GET    /cards/board/{board}?query=&agent=&lot=  a board's cards not archived (those that match `query`, those `agent` serves, those `lot` carries) in its columns, each with its activity;
                                                 `turns`: its capacity, who works and who waits for a place
GET    /cards/home?session=                      where a session belongs: its card and board, or its board (a steward), or nothing
GET    /cards/board/{board}/delivered            what a board has delivered, in clusters by theme (?q=): the ledger alone
GET    /cards/board/{board}/releases             the release of each delivered card: the first tag of the board's repository that holds its pull request's merge commit (outside the ledger: GitHub and git, read on demand)
GET    /cards/board/{board}/stats                what a board has cost and delivered: the ledger alone
GET    /cards/board/{board}/stays                the stays of a board in each state over 30 days, net and raw, with the 30 days before: a read of its own, never polled (it replays each journal), said again for an hour
GET    /cards/board/{board}/waiting              what waits on a board, by reason, whatever its search: the ledger alone
POST   /cards/board/{board}/clone/tidy?repository=   {branches}: retire the worktrees of those spent branches, one at a time, never forced, the branches kept (each worktree, its card and the live sessions are read again just before its removal)
                                                 (card 554; the Director's alone; synchronous, bounded by `TIDY_BUDGET`; 409 `TIDYING` while another tidy runs in that clone)
GET    /cards/board/{board}/clone?repository=    the shape of a board's clone, read from its refs and never fetched (outside the ledger: git, and GitHub for the pull requests of the branches off circuit)
GET    /cards/stats                              every working board on one line (awaiting, running, queued, failed, delivered over 7 days; a post's board and the instance's own have none): the Home's, the ledger alone
GET    /cards/awaiting?board=                    the cards not archived that await the Director, every board or one, the longest wait first, each board's tally
GET    /cards/counts                             every board's cards not archived, by state: the sidebar's bars, the ledger alone
GET    /cards/board/{board}/issues?group=&fresh= the issues of one of its groups, kept a minute by the module Git, read anew with `fresh` (a read of its own, never polled),
                                                 each with the card armed from it
GET    /cards/board/{board}/pulls?group=&fresh=  the open pull requests of one of its pull groups (card 442), read like its issues, each with the card that arms or holds it
                                                 or its refusal (FORK, ARMED, HELD…) and `last_type`, the type of the last card armed from a pull request on the board
GET    /cards/board/{board}/pull?address=        one pull request read by its address (42, #42, owner/name#42 or its URL), the same row: a refusal is said, nothing is armed;
                                                 404 PULL when GitHub does not know it, 422 for an address that is none (a read of its own, never polled)
GET    /cards/{id}                              one card, archived or not: its journal, the sessions it owns, its moves on its board
GET    /cards/{id}/files/{name}                 a file its brief was created with (`brief_files`), shown inline in a sandbox; 404 for a name it does not carry
GET    /cards/{id}/delegations                  the delegations of it that work or gave back and wait to be read: the ledger alone
GET    /cards/{id}/relations                    who worked on it, with whom, and what they said (parties, runs, states, exchanges word for word): the ledger alone
GET    /cards/{id}/instruments?party=           the tools (Bash by command), skills and connectors one party used, over its sessions: the key or name of any of its missions, empty
                                                 its handler; or a steward of the board, counted on the card's runs it did not share (`board_runs` counts the others);
                                                 404 PARTY for another. Read from their traces, on demand (a read of its own, never polled)
GET    /cards/{id}/cost                         what it cost and how that splits: by who worked, by model and family, by phase; the ledger alone
GET    /cards/{id}/tree                         its handler's family, the sessions of its delegations drawn under their owner's current session; 404 without a handler
GET    /cards/{id}/recap                        its last recap, a file read now (a read of its own, never polled): the archivist's words then Debussy's
                                                 figures; null when it has none
POST   /cards/{id}/prune                         the files of its earlier versions dropped, each type of artifact keeping its last (a link, and what the
                                                 Director commented, stay); 409 without a recap or on a card at work
GET    /cards/{id}/timeline                     its journal told as time: a phase per state, its time as work, wait and system
POST   /cards/{id}/title                        {title}  its title becomes `title`, one line (as at its creation); 422 if it is not, 409 if the card is archived
POST   /cards/{id}/theme                        {to}  its theme becomes `to`, one line of 40 characters at most, empty takes it away (ADR 0111); 422 if it is not, 409 if a session changes the theme the Director gave
POST   /cards/{id}/block                        {by, on}  it waits for the card `by` of its board, or no more (`on` false, card 641); 409 on a loop, or for a session taking off the Director's link
POST   /cards/{id}/lot                          {to}  it is carried by the open lot `to` of its board (card 568, ADR 0123), empty takes it away; 422 if its board has no such lot, 409 if the lot is not open (landed or abandoned) or a session changes the lot the Director gave
POST   /cards/{id}/type                         {to}  its type becomes `to`, one of its board's whose path holds its state; 409 otherwise
POST   /cards/{id}/archive                      {reason?}  out of the default lists and off its board, kept with its journal
POST   /cards/{id}/unarchive                    {reason?}  back in the lists and on its board, at its state, which may change again
GET    /cards/servers                           the servers that live in the instance (at most 2), each with its card and its type, the oldest first (ADR 0097): read on a refusal
                                                 `SERVERS` and after a stop, never polled
GET    /cards/{id}/servers/{type}               the server of an artifact of the form `server` as it is now (off, starting, up, failed; ADR 0097): its file read, its process and its port
                                                 probed (a read of its own, polled while it starts or runs); 422 for a type that is no server
POST   /cards/{id}/servers/{type}               launch it on the card's worktree (the Director's, never a session's); 409 NOT_DEPOSITED until the agent deposits a commit, 409 SERVERS when 2 servers already live (the refusal names them); 404 SERVER_CWD
DELETE /cards/{id}/servers/{type}               stop it: its process group ended, off with the reason `manual`
POST   /cards/{id}/pulls/{artifact}/merge       merge the pull request the artifact names, with the recipe its type cites, the Director's alone (card 471): the route answers when it is done (2 minutes at most), the journal says it began meanwhile; 409 WORKING, MERGED, CLOSED, MERGING, 409 RECIPE, 409 PR
POST   /cards/{id}/pause                        {reason?}  put aside: nothing started or told for it until it resumes; 409 on an archived card
POST   /cards/{id}/resume                       back at work: its handler told what was kept, in one message; 409 on an archived card
POST   /cards/{id}/decisions                    {decision, option, note?, seen, comments?, review?}  a decision its board declares, told to its handler, with comments written before it, then the comments on lines of the diff (`review`, as `/review` takes them; 422 DIFF_FILE or DIFF_LINE names the one that is off the diff, and nothing is written), in its transaction (note: the summary, then them)
POST   /cards/{id}/comments                     {artifact, text, mark?, line?, end_line?, excerpt?, nth?, zone?, frame?} or a list of them (100 at most): comments on captures of it, a zone of one or of a prototype a text and no mark (zone: {x, y, w, h} in proportions of the image or of the prototype's frame, or "x,y,w,h"; frame: {w, h}, whole pixels 1 to 10000, only with the zone of a prototype, 422 COMMENT without a zone and COMMENT_FORM on a capture; a zone off the image, or with a mark, a line or a box, is a 422) (a mark, `conform` or `adjust`, is the Director's, on a capture alone, one a capture at most in a batch; the former `validated` is a 422), on any other artifact as a whole (line 0, text only; 422 COMMENT_FORM on a questionnaire), or
                                                 on lines of a text file (line from 1, end_line the last of a range; 422 COMMENT_LINE past its end or before line, COMMENT_FORM on another form; excerpt: the words of the line it is on, told to the handler, 2000 characters at most, blank = none, 422 COMMENT_EXCERPT without a line, with a mark or too long; nth: its rank among its occurrences in the lines, from 1, 422 COMMENT_EXCERPT without excerpt), told once
GET    /cards/{id}/diff?pull=n                  what its branch changed, read on the pull request the artifact n names (card 319); 0 or none: the default read; 404 PULL
                                                 for one the card did not deposit, before git or GitHub is asked
POST   /cards/{id}/review                       {path, line?, end_line?, side?, text} or a list of them  comments on lines of the diff of its
                                                 branch (end_line: a range of consecutive lines of one side; no line, or 0: the whole file,
                                                 with no end_line and no old side), a journal line each (all
                                                 or none), told to its handler in one message; 422 for a file, a line or a range
                                                 not in the diff; it moves nothing

POST   /cards/{id}/walk                         {artifact, step, on?}  the Director validates (on, the default) or reopens the step n (from 1) of a
                                                 walkthrough the card holds: a line `walk` of its journal, told to no one; 422 WALK
                                                 for a deposit that is not the card's or a step outside it
POST   /cards/{id}/answers                      {artifact, question, option?, note?}, a list of them, or {answers, closing?}  answers to questions of a
                                                 questionnaire on it, a journal line each (all or none), told to its handler in one
                                                 message, a closing word at its end; an option, a note or both: a note alone is a free answer; it moves nothing
GET    /cards/{id}/artifacts/{n}                the file of the artifact at line n of its journal, shown inline, never with the right to run a script (a prototype: its own, apart)
GET    /cards/{id}/artifacts/{n}/source         {lines}: the text of a file artifact, line by line, as a comment's line counts them
GET    /cards/{id}/links?fresh=                 what GitHub says of the links deposited on it (kept a minute, anew with `fresh`; read on demand, never by GET /cards/{id})
POST   /cards/{id}/handler                      {text}  a message to its handler, started by it if it has none
POST   /cards/{id}/relaunch                     its handler asked where the card is, then to go on (started if it has none)
POST   /cards/{id}/journal                      {kind, text, to?}  a line of a kind its type declares, told to its handler (an answer, to whom asked); a kind
                                                 that answers another names the line it answers by its place (`to`), which waits"""

from __future__ import annotations

from collections.abc import Callable

from fastapi import APIRouter, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel

from debussy.agent import Learning, Tuned
from debussy.artifact import FORMS, ArtifactSource
from debussy.build import Debussy
from debussy.card import (
    Answer,
    Answered,
    Answers,
    Arm,
    ArmableIssues,
    ArmablePull,
    ArmablePulls,
    Ask,
    AwaitingCards,
    BoardDelivered,
    BoardDoing,
    BoardLines,
    BoardReleases,
    BoardStats,
    BoardStays,
    CardCost,
    CardCounts,
    CardDelegations,
    CardDetail,
    CardDiff,
    CardInstruments,
    CardLinks,
    CardListing,
    CardRelations,
    CardsOnBoard,
    CardView,
    Change,
    CloneTidied,
    CloneTree,
    Comment,
    Commented,
    Comments,
    Decide,
    Decided,
    FoundCards,
    Learn,
    MergeRun,
    NewCard,
    NewRequest,
    Pruned,
    PublishRun,
    Pulled,
    QualityTrend,
    RecapView,
    Requested,
    Review,
    ReviewComment,
    Reviewed,
    ServersView,
    ServerView,
    SessionHome,
    Timeline,
    WaitingCards,
    Walk,
    Write,
    Written,
)
from debussy.session import Attachment, Told, Tree
from debussy_gateway.director import Who
from debussy_gateway.lanes import Route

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


class Block(BaseModel):
    by: int
    on: bool = True


class Tidy(BaseModel):
    branches: list[str]


class Title(BaseModel):
    title: str


class CardWhy(BaseModel):
    reason: str = ""


class CardSay(BaseModel):
    text: str = ""
    files: list[Attachment] = []


class CardTalk(BaseModel):
    text: str = ""
    files: list[Attachment] = []
    conversation: str = ""
    new: bool = False


def router(bricks: Callable[[], Debussy]) -> APIRouter:
    r = APIRouter(route_class=Route, prefix="/cards", tags=["cards"])

    @r.get("", response_model=CardListing)
    def list_cards(
        board: str = "",
        state: str = "",
        q: str = "",
        agent: str = "",
        lot: str = "",
        asked_from: str = "",
        routine: str = "",
        open: bool = False,
        paused: bool = False,
        archived: bool = False,
        all: bool = False,
        limit: int = Query(50, ge=0, le=200),
        offset: int = Query(0, ge=0),
    ) -> CardListing:
        return bricks().cards.list(
            board=board,
            state=state,
            query=q,
            agent=agent,
            lot=lot,
            asked_from=asked_from,
            routine=routine,
            open=open,
            paused=paused,
            archived=None if all else archived,
            limit=limit,
            offset=offset,
            activity=True,
        )

    @r.get("/of-boards", response_model=list[BoardDoing])  # before `/{id}`: the Home reads its boards' cards in one call
    def cards_of_boards(board: list[str] = Query([], max_length=100), ended_days: int = Query(0, ge=0, le=366)) -> list[BoardDoing]:
        return bricks().cards.reads.doing(board, ended_days)

    @r.get("/stats", response_model=BoardLines)  # before `/{id}`
    def card_lines(who: Who) -> BoardLines:
        return bricks().cards.reads.lines(who)

    @r.get("/search", response_model=FoundCards)  # before `/{id}`
    def search_cards(q: str = "", limit: int = Query(8, ge=1, le=50)) -> FoundCards:
        return bricks().cards.search(q, limit)

    @r.get("/tuning", response_model=Tuned)  # before `/{id}`: read once, when the form of a new card opens, never polled
    def card_tuning(board: str, type: str = "", harness: str = "") -> Tuned:
        return bricks().cards.tuning(board, type, harness)

    @r.get("/servers", response_model=ServersView)  # before `/{id}`
    def card_servers() -> ServersView:
        return bricks().cards.servers.live()

    @r.post("", response_model=CardView, status_code=201)
    def create_card(body: NewCard, who: Who) -> CardView:
        return bricks().cards.create(body, who)

    @r.post("/requests", response_model=Requested, status_code=201)
    def request_card(body: NewRequest, who: Who) -> Requested:
        return bricks().cards.create(body, who)

    @r.post("/arm", response_model=CardView, status_code=201)
    def arm_card(body: Arm | Pulled, who: Who) -> CardView:
        return bricks().cards.create(body, who)

    @r.get("/board/{board}", response_model=CardsOnBoard)
    def cards_on_board(board: str, who: Who, query: str = "", agent: str = "", lot: str = "") -> CardsOnBoard:
        return bricks().cards.reads.on_board(board, query, agent=agent, lot=lot, caller=who)

    @r.get("/counts", response_model=CardCounts)
    def card_counts(who: Who) -> CardCounts:
        return bricks().cards.reads.counts(who)

    @r.get("/awaiting", response_model=AwaitingCards)
    def awaiting_cards(who: Who, board: str = "") -> AwaitingCards:
        return bricks().cards.reads.awaiting(board, who)

    @r.get("/board/{board}/delivered", response_model=BoardDelivered)
    def board_delivered(board: str, q: str = "") -> BoardDelivered:
        return bricks().cards.reads.delivered(board, q)

    @r.get("/board/{board}/releases", response_model=BoardReleases)
    def board_releases(board: str) -> BoardReleases:
        return bricks().cards.reads.releases(board)

    @r.get("/board/{board}/stats", response_model=BoardStats)
    def board_stats(board: str) -> BoardStats:
        return bricks().cards.reads.stats(board)

    @r.get("/board/{board}/clone", response_model=CloneTree)
    def board_clone(board: str, repository: str = "") -> CloneTree:
        return bricks().cards.clones.tree(board, repository)

    @r.post("/board/{board}/clone/tidy", response_model=CloneTidied)
    def board_clone_tidy(board: str, body: Tidy, who: Who, repository: str = "") -> CloneTidied:
        return bricks().cards.clones.tidy(board, body.branches, repository, who)

    @r.get("/board/{board}/stays", response_model=BoardStays)
    def board_stays(board: str) -> BoardStays:
        return bricks().cards.reads.stays(board)

    @r.get("/board/{board}/quality", response_model=QualityTrend)
    def board_quality(board: str) -> QualityTrend:
        return bricks().cards.reads.trend(board)

    @r.get("/board/{board}/waiting", response_model=WaitingCards)
    def waiting_cards(board: str, who: Who) -> WaitingCards:
        return bricks().cards.reads.waiting(board, who)

    @r.get("/board/{board}/issues", response_model=ArmableIssues)
    def armable_issues(board: str, group: str = "", fresh: bool = Query(False)) -> ArmableIssues:
        return bricks().cards.arming.issues(board, group, fresh)

    @r.get("/board/{board}/pulls", response_model=ArmablePulls)
    def armable_pulls(board: str, group: str = "", fresh: bool = Query(False)) -> ArmablePulls:
        return bricks().cards.arming.pulls(board, group, fresh)

    @r.get("/board/{board}/pull", response_model=ArmablePull)
    def armable_pull(board: str, address: str) -> ArmablePull:
        return bricks().cards.arming.pull(board, address)

    @r.get("/home", response_model=SessionHome)
    def session_home(session: str) -> SessionHome:
        return bricks().cards.home(session)

    @r.get("/{id}", response_model=CardDetail)
    def get_card(id: str, who: Who) -> CardDetail:
        return bricks().cards.get(id, who)

    @r.get("/{id}/diff", response_model=CardDiff)
    def diff(id: str, pull: int = 0) -> CardDiff:
        return bricks().cards.diffs.diff(id, pull)

    @r.get("/{id}/timeline", response_model=Timeline)
    def card_timeline(id: str) -> Timeline:
        return bricks().cards.trace.timeline(id)

    @r.get("/{id}/recap", response_model=RecapView | None)
    def card_recap(id: str) -> RecapView | None:
        return bricks().cards.recap_of(id)

    @r.post("/{id}/prune", response_model=Pruned)
    def card_prune(id: str, who: Who) -> Pruned:
        return bricks().cards.deposits.prune(id, who)

    @r.get("/{id}/cost", response_model=CardCost)
    def card_cost(id: str) -> CardCost:
        return bricks().cards.trace.cost(id)

    @r.get("/{id}/delegations", response_model=CardDelegations)
    def card_delegations(id: str) -> CardDelegations:
        return bricks().cards.trace.delegations(id)

    @r.get("/{id}/relations", response_model=CardRelations)
    def card_relations(id: str) -> CardRelations:
        return bricks().cards.trace.relations(id)

    @r.get("/{id}/instruments", response_model=CardInstruments)
    def card_instruments(id: str, party: str = "") -> CardInstruments:
        return bricks().cards.trace.instruments(id, party)

    @r.get("/{id}/tree", response_model=Tree)
    def card_tree(id: str) -> Tree:
        return bricks().cards.trace.tree(id)

    @r.post("/{id}/title", response_model=CardView)
    def rename_card(id: str, body: Title, who: Who) -> CardView:
        return bricks().cards.set(id, Change.titled(body.title), who)

    @r.post("/{id}/lot", response_model=CardView)
    def set_card_lot(id: str, body: To, who: Who) -> CardView:
        return bricks().cards.set(id, Change.lotted(body.to), who)

    @r.post("/{id}/block", response_model=CardView)
    def block_card(id: str, body: Block, who: Who) -> CardView:
        return bricks().cards.set(id, Change.blocked(str(body.by), on=body.on), who)

    @r.post("/{id}/theme", response_model=CardView)
    def set_card_theme(id: str, body: To, who: Who) -> CardView:
        return bricks().cards.set(id, Change.themed(body.to), who)

    @r.post("/{id}/type", response_model=CardView)
    def set_card_type(id: str, body: To, who: Who) -> CardView:
        return bricks().cards.set(id, Change.to_type(body.to), who)

    @r.post("/{id}/archive", response_model=CardView)
    def archive_card(id: str, who: Who, body: CardWhy | None = None) -> CardView:
        return bricks().cards.set(id, Change.archived(reason=body.reason if body else ""), who)

    @r.post("/{id}/pause", response_model=CardView)
    def pause_card(id: str, who: Who, body: CardWhy | None = None) -> CardView:
        return bricks().cards.set(id, Change.aside(reason=body.reason if body else ""), who)

    @r.get("/{id}/servers/{type}", response_model=ServerView)
    def card_server(id: str, type: str) -> ServerView:
        return bricks().cards.servers.read(id, type)

    @r.post("/{id}/servers/{type}", response_model=ServerView)
    def serve_card(id: str, type: str, who: Who) -> ServerView:
        return bricks().cards.servers.switch(id, type, True, who)

    @r.delete("/{id}/servers/{type}", response_model=ServerView)
    def stop_card_server(id: str, type: str, who: Who) -> ServerView:
        return bricks().cards.servers.switch(id, type, False, who)

    @r.post("/{id}/pulls/{artifact}/merge", response_model=MergeRun)
    def merge_pull(id: str, artifact: int, who: Who) -> MergeRun:
        return bricks().cards.merges.merge(id, artifact, who)

    @r.post("/{id}/pulls/{artifact}/publish", response_model=PublishRun)
    def publish_pull(id: str, artifact: int, who: Who) -> PublishRun:
        return bricks().cards.merges.publish(id, artifact, who)

    @r.post("/{id}/relieve", response_model=Told)
    def relieve_card(id: str, who: Who, body: CardWhy | None = None) -> Told:
        return bricks().cards.relieve(id, body.reason if body else "", who)

    @r.post("/{id}/resume", response_model=CardView)
    def resume_card(id: str, who: Who) -> CardView:
        return bricks().cards.set(id, Change.aside(on=False), who)

    @r.post("/{id}/unarchive", response_model=CardView)
    def unarchive_card(id: str, who: Who, body: CardWhy | None = None) -> CardView:
        return bricks().cards.set(id, Change.archived(on=False, reason=body.reason if body else ""), who)

    @r.post("/{id}/decisions", response_model=Decided)
    def decide_card(id: str, body: Decide, who: Who) -> Decided:
        return bricks().cards.write(id, body, who)

    @r.post("/{id}/demand", response_model=Written)
    def demand_card(id: str, body: Ask, who: Who) -> Written:
        return bricks().cards.write(id, body, who)

    @r.post("/{id}/answers", response_model=Answered)
    def answer_card(id: str, body: Answer | list[Answer] | Answers, who: Who) -> Answered:
        return bricks().cards.write(id, Answers(answers=body) if isinstance(body, list) else body, who)

    @r.post("/{id}/comments", response_model=Commented)
    def comment_card(id: str, body: Comment | list[Comment], who: Who) -> Commented:
        return bricks().cards.write(id, Comments(comments=body) if isinstance(body, list) else body, who)

    @r.post("/{id}/review", response_model=Reviewed)
    def review_card(id: str, body: ReviewComment | list[ReviewComment], who: Who) -> Reviewed:
        return bricks().cards.write(id, Review(comments=body) if isinstance(body, list) else body, who)

    @r.post("/{id}/walk", response_model=Written)
    def walk_card(id: str, body: Walk, who: Who) -> Written:
        return bricks().cards.write(id, body, who)

    @r.get("/{id}/artifacts/{n}", response_class=FileResponse)
    def card_artifact(id: str, n: str) -> FileResponse:
        f = bricks().cards.deposits.artifact(id, n)
        return FileResponse(
            f.path, filename=f.name, content_disposition_type="inline", headers=PROTOTYPE if FORMS[f.form].frame else ISOLATED
        )

    @r.get("/{id}/files/{name}", response_class=FileResponse)
    def card_file(id: str, name: str) -> FileResponse:
        return FileResponse(bricks().cards.attachment(id, name), content_disposition_type="inline", headers=ISOLATED)

    @r.get("/{id}/artifacts/{n}/source", response_model=ArtifactSource)
    def card_artifact_source(id: str, n: str) -> ArtifactSource:
        return bricks().cards.deposits.source(id, n)

    @r.get("/{id}/links", response_model=CardLinks)
    def card_links(id: str, fresh: bool = Query(False)) -> CardLinks:
        return bricks().cards.diffs.links(id, fresh)

    @r.post("/{id}/journal", response_model=Written)
    def write_card_journal(id: str, body: Write, who: Who) -> Written:
        return bricks().cards.write(id, body, who)

    @r.post("/{id}/handler", response_model=Told)
    def tell_card_handler(id: str, body: CardSay, who: Who) -> Told:
        return bricks().cards.tell(id, body.text, who, body.files)

    @r.post("/{id}/journal/{line}/retell", response_model=Told)
    def retell_card_answer(id: str, line: int, who: Who, body: CardSay = CardSay()) -> Told:  # noqa: B008
        return bricks().cards.tell(id, body.text, who, body.files, line)

    @r.post("/{id}/agents/{agent}/conversations", response_model=Told, status_code=201)
    def talk_about_card(id: str, agent: str, body: CardTalk, who: Who) -> Told:
        return bricks().cards.converse(id, agent, body.text, who, conversation=body.conversation, new=body.new, files=body.files)

    @r.post("/{id}/relaunch", response_model=Told)
    def relaunch_card(id: str, who: Who) -> Told:
        return bricks().cards.relaunch(id, who)

    return r


def learning_router(bricks: Callable[[], Debussy]) -> APIRouter:
    """`POST /agents/{id}/learn`, the one route of an agent's address that Card serves (ADR 0042, D8): `agent.py` names no brick above Agent."""
    r = APIRouter(route_class=Route, tags=["cards"])

    @r.post("/agents/{id}/learn", response_model=CardView, status_code=201)
    def learn(id: str, body: Learning, who: Who) -> CardView:
        """A card of the instance's own board, born to make the agent learn from the assignments the body chooses: 404 an unknown agent;
        409 nothing to read, no own board (NO_SELF_BOARD) or one of this agent's learning still open (LEARNING)."""
        return bricks().cards.create(Learn(id, body), who)

    return r
