"""board: the Board brick over HTTP. Each route parses, calls `Boards`, returns its view; the director is the caller.

GET    /boards?q=&limit=&offset=     a page of boards, by id (limit: 50, at most 200), each as a list draws it (its name, its look, its
                                     states, its pause: every page reads it, what its card types carry is read on the board), how many
                                     match, those being created, and the files that are no board
POST   /boards                       {id, name?, brief?, repository?, clone?}  a board initiated (201): its Board Steward is born in
                                     the instance's repository and writes its file; 404 NO_INSTANCE without an instance
GET    /boards/{id}                  one board: its active definition (its `repositories`, one by default), its clone, its steward and the sessions it owns, its
                                     journal (no file: the console polls it); `problem` says why its active definition no longer
                                     reads
GET    /boards/{id}/removal          what goes with it if it is deleted: its cards, archived ones too (the console reads it when
                                     its confirmation opens)
DELETE /boards/{id}                  the board deleted with its cards, file and rows: the Director's, not undone; answers what went;
                                     409 POSTE for a post's board
GET    /boards/{id}/file             its file beside its active definition (same | changed | invalid | missing), a read of the
                                     folder: the console reads it when it shows it, not on every tick
GET    /boards/{id}/versions         the last 50 versions of its file, newest first, each with its authors and changed lines, or why there
                                     is none (`absent`: no_repository | never_committed); 409 HISTORY when git cannot say. The console
                                     reads it when it shows it
GET    /boards/{id}/workflow         its states, whence each is entered, what it takes, its card types, in words (`text`), from its active
                                     definition alone; 409 UNREADABLE
GET    /boards/{id}/card-type?type=  one card type in words (the first when `type` is empty; 404 TYPE), likewise
PATCH  /boards/{id}            {name?, description?, icon?, color?}  its name, description, icon or colour changed alone in its file
PUT    /boards/{id}/definition       {text}  the definition replaced, checked whole; 422 with the mistake's place, nothing changed
GET    /boards/{id}/steward          its steward's conversations, archived ones too, newest first (the detail only tallies them)
POST   /boards/{id}/steward          {text, conversation?, new?}  a message to its Board Steward, in the conversation named (archived or
                                     not; 404 CONVERSATION), a new one, or by default the newest not archived; the journal keeps it
POST   /boards/{id}/recruits/{agent}/conversations   {text, conversation?, new?}  the Director's message to a recruit of the board, in one of
                                     its conversations about it (read-only, declared; 404 CONVERSATION; 409 NOT_RECRUIT for an agent that is
                                     none of the team)
GET    /boards/{id}/recruits/{agent}/conversations   its conversations about the board, newest first, and `read_only` (declared | real)
PUT    /boards/{id}/hidden          the board hidden from the sidebar of the Director signed in, theirs alone (card 287); 204, 409 NO_LOGIN with no login
DELETE /boards/{id}/hidden          the board shown again in it; 204. `GET /boards` says `hidden` for whoever reads it
PUT    /boards/{id}/pause           {paused, state?}  the board paused or resumed, or the state (ADR 0048, 0037; an unknown or end state 422), the ledger's
GET    /boards/{id}/recruits/{agent}/work   what the agent does on the board (card 171): the cards it serves, its sessions there not archived
                                     (the work first, the conversations last) and those it holds elsewhere; the ledger alone, empty for an agent with no work
GET    /boards/{id}/stewards         what watches it (card 56): its task stewards and stage stewards (the archivist among them), each with its post read
                                     without drawing, its assignments, the cost of each and of each of its stewards (reliefs included), their last words, the cards each keeps
                                     (the try n of N, since when, whether the Director is asked), the notices a suspended post holds, the cards told and
                                     to tell, the next due; the ledger alone
PUT    /boards/{id}/stewards/{post}  {on}  the steward's post (`watch`, or `stage:<state>`, encoded `stage%3A<state>`) switched on or off on
                                     this machine (the ledger's, never the file): what watches the board as it is; 404 STEWARD
POST   /boards/{id}/stewards/{post}/relieve  {reason, name?}  the steward of that post relieved now by the Director (card 80): a new one told
                                     what its former kept; 409 WORKING (at work) or OFF (post switched off), 422 WHY (no reason), 404 STEWARD
GET    /boards/{id}/routines        its routines, each where it is: its last card, when it is due, what holds it back (ADR 0041); the
                                     quota is read, so the console reads it apart from the board's cards
POST   /boards/{id}/routines/{routine}/run   the routine's card opened now, whatever holds it back (201); 404 ROUTINE
PUT    /boards/{id}/routines/{routine}       {on}  the routine switched on or off on this machine (the ledger's); 404 ROUTINE
PUT    /boards/{id}/capacity        {value}  how many of its cards may work at once (0: no limit; 0 to 99, else 422), the ledger's
GET    /boards/{id}/queue-share     how many of its jobs the queue lets run at once (0: none, only the instance's cap holds them), the ledger's
PUT    /boards/{id}/queue-share     {value}  that share set (0 to 99, else 422; the Director's)
GET    /boards/{id}/test            the steps `debussy test` runs for its cards (`[[test]]` in its file), in order, from its active definition alone
POST   /boards/{id}/types            {id, label?, brief?}  a card type asked of its steward, who writes it in its file; 409 EXISTS
PUT    /boards/{id}/preset          {name}  one of its presets applied at once (ADR 0054; 404 PRESET), the ledger's; answers the board
PUT    /boards/{id}/clone            {path, repository?}  the path of the clone of its repository (its id; none: the default one) on this
                                     machine, absolute ("": in the runtime); 422 for a repository it does not have
PUT    /boards/{id}/groups           {id, label?, state?, assignee?, milestone?, status?, repository?, kind?, labels?}  one of its issue groups (or, `kind: pulls`, pull groups), by `labels` (all of them; none: no filter) set (kept by the
                                     ledger), on one of the board's repositories (its id; none: the default one; 422 for one it does not have)
DELETE /boards/{id}/groups/{group}   one of its issue groups removed; 404 GROUP
PUT    /boards/{id}/lots             {name, goal?, state?}   one of its lots set (born open; a name over 40 characters or a goal over 600 is 422), its goal changed, or its
                                     `state` (`open`, `landed`, `abandoned`); answers its lots
POST   /boards/{id}/lots/{lot}/rename  {to}  the lot renamed, its cards and conversations following (card 663), an open lot's steward told (card 665; `untold`: why not); answers its lots; 404 LOT,
                                     409 LOT_TAKEN (another lot holds the name, once folded), 422 the name's rule
DELETE /boards/{id}/lots/{lot}      one of its lots removed; 404 LOT
POST   /boards/{id}/lots/{lot}/conversations   {text, conversation?, new?}  the Director's message to the steward of the lot (card 598, ADR 0123
                                     D7), in one of the lot's conversations (`new`, `conversation`), born at the first message; 404 LOT or CONVERSATION, 409 NO_LOT_STEWARD (no `[lots] steward`
                                     in the board's file) or LOT_NOT_OPEN (the lot landed or abandoned: its conversations are read until it is reopened)
GET    /boards/{id}/lots/{lot}/conversations   its conversations, archived ones too, newest first, `steward` (the post's agent, empty for none), `steward_name`;
                                     404 LOT

GET    /library/boards               the boards the plugged libraries offer (`BoardOffer`: `update` set when the file moved in its source, a pill);
                                     a read of the copies, the console reads it when it shows it, never polled
GET    /library/boards/{word}/preview?source=   the screen of trust (`BoardPreview`: the file whole, its states and types, each post's answer,
                                     its repository slots, the `[[test]]` steps and routines as written); written nowhere; 404 NO_SOURCE |
                                     NO_BOARD, 422 DEFINITION
POST   /library/boards/{word}/pull   {source, version, versions, repositories}  pulls the board with its tree, exactly what the preview
                                     showed: `version` the board's, `versions` each source's the screen read, `repositories` the owner/name
                                     named in each slot (written in the file, read again); the tree checked whole, then written from the
                                     bottom up (skills, avatars, agents, the board, at an emitted id; 201 not used: 200); 409 MOVED,
                                     MISSING_AGENT or EXISTS, 422 BAD_AGENT, BAD_COMMAND, SLOT or DEFINITION, nothing written

A card is put on a board by `POST /cards` and moved by `POST /cards/{id}/state`: its board admits the move, or 409 says why (422
for a state it does not declare; 409 UNREADABLE while its definition no longer reads)."""

from __future__ import annotations

from collections.abc import Callable

from fastapi import APIRouter, Query, Response
from pydantic import BaseModel, Field

from debussy.agent import AssignmentView
from debussy.board import (
    ApplyPreset,
    BoardCreated,
    BoardDetail,
    BoardListing,
    BoardOffer,
    BoardPreview,
    BoardVersions,
    BoardView,
    CapacityView,
    CardTypeText,
    Checked,
    CloneView,
    Describe,
    Designate,
    FileView,
    GroupIssues,
    IssueGroups,
    Lots,
    LotTalk,
    NewBoard,
    NewRecruit,
    NewType,
    PauseView,
    QueueShareView,
    Recruit,
    Recruitable,
    Removal,
    Routines,
    RoutineState,
    SetCapacity,
    SetLot,
    SetPause,
    SetQueueShare,
    Stewards,
    Talks,
    TestStepView,
    WorkflowText,
)
from debussy.build import Debussy
from debussy.card import AgentWork, CardView, RoutineRun
from debussy.session import Attachment, Told
from debussy_gateway.director import Who
from debussy_gateway.lanes import Route


class Text(BaseModel):
    text: str


class Say(Text):
    text: str = ""
    conversation: str = ""
    new: bool = False
    files: list[Attachment] = []


class Named(BaseModel):
    name: str = Field(min_length=1)


class Relot(BaseModel):
    to: str


class Switch(BaseModel):
    on: bool
    why: str = ""  # of a switch off, one line


class BoardPull(BaseModel):
    source: str
    version: str = ""
    versions: dict[str, str] = {}
    repositories: dict[str, str] = {}


class Relieve(BaseModel):
    reason: str = ""  # the Director's why: required, the brick says 422 WHY when it is empty
    name: str = ""


def router(bricks: Callable[[], Debussy]) -> APIRouter:
    r = APIRouter(route_class=Route, prefix="/boards", tags=["boards"])

    @r.get("", response_model=BoardListing)
    def list_boards(who: Who, q: str = "", limit: int = Query(50, ge=0, le=200), offset: int = Query(0, ge=0)) -> BoardListing:
        return bricks().boards.list(query=q, limit=limit, offset=offset, caller=who)

    @r.post("", response_model=BoardCreated, status_code=201)
    def create_board(body: NewBoard, who: Who) -> BoardCreated:
        return bricks().boards.create(body, who)

    @r.post("/check", response_model=Checked)
    def check_board(body: Text) -> Checked:
        return bricks().boards.check(body.text)

    @r.get("/{id}", response_model=BoardDetail)
    def get_board(id: str) -> BoardDetail:
        return bricks().boards.get(id)

    @r.get("/{id}/removal", response_model=Removal)
    def board_removal(id: str) -> Removal:
        return bricks().boards.removal(id)

    @r.delete("/{id}", response_model=Removal)
    def delete_board(id: str, who: Who) -> Removal:
        return bricks().boards.delete(id, who)

    @r.get("/{id}/recruits", response_model=list[Recruit])
    def get_recruits(id: str) -> list[Recruit]:
        return bricks().boards.recruits.on_board(id)

    @r.get("/{id}/recruitable", response_model=list[Recruitable])
    def get_recruitable(id: str) -> list[Recruitable]:
        return bricks().boards.recruits.recruitable(id)

    @r.post("/{id}/recruits", response_model=BoardView)
    def recruit(id: str, body: NewRecruit, who: Who) -> BoardView:
        return bricks().boards.recruits.recruit(id, body, who)

    @r.delete("/{id}/recruits/{agent}", response_model=BoardView)
    def dismiss(id: str, agent: str, who: Who) -> BoardView:
        return bricks().boards.recruits.dismiss(id, agent, who)

    @r.post("/{id}/recruits/{agent}/conversations", response_model=Told, status_code=201)
    def talk_to_recruit(id: str, agent: str, body: Say, who: Who) -> Told:
        return bricks().boards.recruits.talk(id, agent, body.text, who, conversation=body.conversation, new=body.new, files=body.files)

    @r.get("/{id}/recruits/{agent}/conversations", response_model=Talks)
    def recruit_conversations(id: str, agent: str) -> Talks:
        return bricks().boards.recruits.talks(id, agent)

    @r.get("/{id}/file", response_model=FileView)
    def board_file(id: str) -> FileView:
        return bricks().boards.file(id)

    @r.get("/{id}/versions", response_model=BoardVersions)
    def board_versions(id: str) -> BoardVersions:
        return bricks().boards.versions(id)

    @r.get("/{id}/workflow", response_model=WorkflowText)
    def board_workflow(id: str) -> WorkflowText:
        return bricks().boards.workflow(id)

    @r.get("/{id}/card-type", response_model=CardTypeText)
    def board_card_type(id: str, type: str = "") -> CardTypeText:
        return bricks().boards.card_type(id, type)

    @r.put("/{id}/definition", response_model=BoardView)
    def edit_board(id: str, body: Text, who: Who) -> BoardView:
        return bricks().boards.edit(id, body.text, who)

    @r.patch("/{id}", response_model=BoardView)
    def describe_board(id: str, body: Describe, who: Who) -> BoardView:
        return bricks().boards.describe(id, body, who)

    @r.get("/{id}/steward", response_model=list[AssignmentView])
    def steward_conversations(id: str) -> list[AssignmentView]:
        return bricks().boards.steward_conversations(id)

    @r.post("/{id}/steward", response_model=Told)
    def tell_steward(id: str, body: Say, who: Who) -> Told:
        return bricks().boards.tell(id, body.text, who, conversation=body.conversation, new=body.new, files=body.files)

    @r.get("/{id}/recruits/{agent}/work", response_model=AgentWork)
    def agent_work(id: str, agent: str) -> AgentWork:
        return bricks().cards.reads.agent_work(id, agent)

    @r.get("/{id}/stewards", response_model=Stewards)
    def board_stewards(id: str) -> Stewards:
        return bricks().boards.stewards.on_board(id)

    @r.put("/{id}/stewards/{post}", response_model=Stewards)
    def switch_steward(id: str, post: str, body: Switch, who: Who) -> Stewards:
        return bricks().boards.stewards.switch(id, post, body.on, who)

    @r.post("/{id}/stewards/{post}/relieve", response_model=Told)
    def relieve_steward(id: str, post: str, body: Relieve, who: Who) -> Told:
        return bricks().boards.stewards.relieve(id, post, body.reason, body.name, who)

    @r.get("/{id}/routines", response_model=Routines)
    def board_routines(id: str) -> Routines:
        return bricks().boards.routines.on_board(id)

    @r.post("/{id}/routines/{routine}/run", response_model=CardView, status_code=201)
    def run_routine(id: str, routine: str, who: Who) -> CardView:
        return bricks().cards.create(RoutineRun(id, routine), who)

    @r.put("/{id}/routines/{routine}", response_model=RoutineState)
    def switch_routine(id: str, routine: str, body: Switch, who: Who) -> RoutineState:
        return bricks().boards.routines.switch(id, routine, body.on, who, body.why)

    @r.put("/{id}/capacity", response_model=CapacityView)
    def set_capacity(id: str, body: SetCapacity, who: Who) -> CapacityView:
        return bricks().boards.pace.set_capacity(id, body, who)

    @r.put("/{id}/preset", response_model=BoardView)
    def apply_preset(id: str, body: Named, who: Who) -> BoardView:
        return bricks().boards.pace.apply_preset(id, ApplyPreset(preset=body.name), who)

    @r.get("/{id}/queue-share", response_model=QueueShareView)
    def get_queue_share(id: str) -> QueueShareView:
        return QueueShareView(board=id, share=bricks().boards.pace.queue_share(id))

    @r.put("/{id}/queue-share", response_model=QueueShareView)
    def set_queue_share(id: str, body: SetQueueShare, who: Who) -> QueueShareView:
        return bricks().boards.pace.set_queue_share(id, body, who)

    @r.get("/{id}/test", response_model=list[TestStepView])
    def get_test_steps(id: str) -> list[TestStepView]:
        return bricks().boards.test_steps(id)

    @r.put("/{id}/hidden", status_code=204, response_class=Response)
    def hide_board(id: str, who: Who) -> None:
        bricks().boards.hide(id, True, who)

    @r.delete("/{id}/hidden", status_code=204, response_class=Response)
    def show_board(id: str, who: Who) -> None:
        bricks().boards.hide(id, False, who)

    @r.put("/{id}/pause", response_model=PauseView)
    def set_pause(id: str, body: SetPause, who: Who) -> PauseView:
        return bricks().boards.pace.set_pause(id, body, who)

    @r.post("/{id}/types", response_model=Told)
    def ask_type(id: str, body: NewType, who: Who) -> Told:
        return bricks().boards.ask_type(id, body, who)

    @r.put("/{id}/clone", response_model=CloneView)
    def designate_clone(id: str, body: Designate, who: Who) -> CloneView:
        return bricks().boards.designate(id, body.path, who, body.repository)

    @r.put("/{id}/groups", response_model=IssueGroups)
    def set_issue_group(id: str, body: GroupIssues, who: Who) -> IssueGroups:
        return bricks().boards.issue_groups.set(id, body, who)

    @r.delete("/{id}/groups/{group}", response_model=IssueGroups)
    def remove_issue_group(id: str, group: str, who: Who) -> IssueGroups:
        return bricks().boards.issue_groups.remove(id, group, who)

    @r.put("/{id}/lots", response_model=Lots)
    def set_lot(id: str, body: SetLot, who: Who) -> Lots:
        return bricks().boards.lots.set(id, body, who)

    @r.post("/{id}/lots/{lot}/conversations", response_model=Told, status_code=201)
    def tell_lot_steward(id: str, lot: str, body: Say, who: Who) -> Told:
        return bricks().boards.tell(id, body.text, who, conversation=body.conversation, new=body.new, files=body.files, lot=lot)

    @r.get("/{id}/lots/{lot}/conversations", response_model=LotTalk)
    def lot_conversations(id: str, lot: str) -> LotTalk:
        return bricks().boards.lots.talk(id, lot)

    @r.post("/{id}/lots/{lot}/rename", response_model=Lots)
    def rename_lot(id: str, lot: str, body: Relot, who: Who) -> Lots:
        return bricks().boards.lots.rename(id, lot, body.to, who)

    @r.delete("/{id}/lots/{lot}", response_model=Lots)
    def remove_lot(id: str, lot: str, who: Who) -> Lots:
        return bricks().boards.lots.remove(id, lot, who)

    return r


def library_router(bricks: Callable[[], Debussy]) -> APIRouter:
    r = APIRouter(route_class=Route, prefix="/library/boards", tags=["library"])

    @r.get("", response_model=list[BoardOffer])
    def offered_boards() -> list[BoardOffer]:
        return bricks().boards.templates.offered()

    @r.get("/{word}/preview", response_model=BoardPreview)
    def preview_board(word: str, source: str) -> BoardPreview:
        return bricks().boards.templates.preview(word, source)

    @r.post("/{word}/pull", response_model=BoardOffer)
    def pull_board(word: str, body: BoardPull, who: Who) -> BoardOffer:
        return bricks().boards.templates.pull(word, who, body.source, body.version, body.versions, body.repositories)

    return r
