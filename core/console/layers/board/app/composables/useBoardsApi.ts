// The gateway's relay for the Board brick: a function per route, no rule. The shapes are in utils/boards.ts. A board's cards go
// through the card's routes (/cards), its steward's conversation is the Session layer's: the layer imports nothing from
// another layer. Only the brick's other composables call it; the pages go through them.
import type { Schemas } from "~/utils/gateway.gen";
import type { BoardQuality } from "../utils/boardQuality";
import type { BoardStewards } from "../utils/boardStewards";
import type { BoardConversation, BoardRecruit, BoardRecruitable, BoardTalks, BoardRecruitTalk, BoardTalk, BoardAgentWork } from "../utils/boardTeam";
import type { BoardArmable, BoardArming, BoardGroupForm } from "../utils/boardArming";
import type { BoardPull, BoardPulls } from "../utils/boardArmPull";
import type { BoardCards, BoardClone, BoardDetail, BoardFile, BoardListing, BoardRemoval, BoardTold, BoardView, BoardChecked, NewBoardCard } from "../utils/boards";
import type { BoardStats } from "../utils/boardStats";
import type { BoardDelivered, BoardReleases } from "../utils/boardDelivered";
import { BOARD_ROUTINE_CARDS, type BoardRoutine } from "../utils/boardRoutines";
import type { BoardAwaiting } from "../utils/boardWaiting";
const at = (id: string) => `/api/boards/${encodeURIComponent(id)}`;

export const useBoardsApi = (gateway = useGateway()) => ({   // with the Director's session (ADR 0027)
  /** The boards, by id, and the files of the folder that are no boards (yet). */
  list: (q = "") => gateway<BoardListing>("/api/boards", { query: { q, limit: 200 } }),
  /** A board as the ledger keeps it, with its clone and its sessions: cheap, read again and again. */
  detail: (id: string) => gateway<BoardDetail>(at(id)),
  /** Its file beside its active definition: a read of the folder, done when it is shown, not on every tick. */
  file: (id: string) => gateway<BoardFile>(`${at(id)}/file`),
  /** What goes with the board if it is deleted (its cards, archived ones too): read when the confirmation opens. */
  removal: (id: string) => gateway<BoardRemoval>(`${at(id)}/removal`),
  /** The board put out of the calling Director's sidebar (the others' stay): it runs as before, nothing answers (204). A Director with a login only. */
  hide: (id: string) => gateway<unknown>(`${at(id)}/hidden`, { method: "PUT" }),
  /** The board back in the calling Director's sidebar. */
  show: (id: string) => gateway<unknown>(`${at(id)}/hidden`, { method: "DELETE" }),
  /** The board deleted, with its cards, file and rows; answers what went. Not undone. */
  remove: (id: string) => gateway<BoardRemoval>(at(id), { method: "DELETE" }),
  /** A board initiated: its Board Steward is born in the instance's repository and writes its file. */
  create: async (body: Omit<Schemas["NewBoard"], "files">, files: File[] = []) => gateway<BoardTold>("/api/boards", { method: "POST", body: { ...body, ...(files.length ? { files: await Promise.all(files.map(toUpload)) } : {}) } }),
  /** A draft read as a board, without saving it: its workflow to draw, or its first mistake (422). */
  check: (text: string) => gateway<BoardChecked>("/api/boards/check", { method: "POST", body: { text } }),
  /** The whole definition replaced: checked, written to its file and adopted; a mistake changes nothing. */
  edit: (id: string, text: string) => gateway<BoardView>(`${at(id)}/definition`, { method: "PUT", body: { text } }),
  /** Its name, description, icon or colour changed alone, in its file (what is not given stays). */
  describe: (id: string, body: Schemas["Describe"]) => gateway<BoardView>(at(id), { method: "PATCH", body }),
  /** Its steward's conversations, archived ones too, newest first: read when its thread opens (the detail only tallies them). */
  stewardTalks: (id: string) => gateway<BoardConversation[]>(`${at(id)}/steward`),
  /** A message to the board's steward, in the conversation `talk` names, a new one, or by default the newest not archived. */
  tell: (id: string, text: string, talk: BoardTalk = {}, files: { name: string; data: string }[] = []) => gateway<BoardTold>(`${at(id)}/steward`, { method: "POST", body: { text, files, ...talk } }),
  /** A conversation with the steward closed by its outcome, `done` or `dropped` (ADR 0092), by its assignment's key: its sessions are archived, its name is free. */
  closeSteward: (key: string, outcome: "done" | "dropped") => gateway<Schemas["AssignmentView"]>(`/api/assignments/${encodeURIComponent(key)}/close`, { method: "POST", body: { outcome } }),
  /** A card type asked of the board: its steward is told to write it in the board's file. */
  askType: async (id: string, body: Omit<Schemas["NewType"], "files">, files: File[] = []) => gateway<BoardTold>(`${at(id)}/types`, { method: "POST", body: { ...body, ...(files.length ? { files: await Promise.all(files.map(toUpload)) } : {}) } }),
  /** The agents that hold a post of the board, its head first: their files are read, so it is read once, never polled. */
  recruits: (id: string) => gateway<BoardRecruit[]>(`${at(id)}/recruits`),
  /** The agents the board could recruit (declared by the instance, not of its team): read when the Director opens the list. */
  recruitable: (id: string) => gateway<BoardRecruitable[]>(`${at(id)}/recruitable`),
  /** An agent recruited into the team (`[board] recruits` of its file), or with `post` to hold that post of the board. */
  recruitInto: (id: string, agent: string, post = "") => gateway<BoardView>(`${at(id)}/recruits`, { method: "POST", body: post ? { agent, post } : { agent } }),
  /** A recruit sent away from the team; a holder is refused (409) with the reason. */
  dismiss: (id: string, agent: string) => gateway<BoardView>(`${at(id)}/recruits/${encodeURIComponent(agent)}`, { method: "DELETE" }),
  /** The conversations of a recruit about this board, newest first, and how it is held to read: read when its panel is opened. */
  recruitTalks: (id: string, agent: string) => gateway<BoardTalks>(`${at(id)}/recruits/${encodeURIComponent(agent)}/conversations`),
  /** A message from the Director to a recruit about this board (read-only, at its place), in the conversation `talk` names, a new one, or by default the newest not archived (ADR 0050). */
  recruitTell: (id: string, agent: string, text: string, talk: BoardRecruitTalk = {}) =>
    gateway<BoardTold>(`${at(id)}/recruits/${encodeURIComponent(agent)}/conversations`, { method: "POST", body: { text, ...talk } }),
  /** What an agent does on the board: its cards and sessions, from the ledger alone; read while its peek or panel is open. */
  agentWork: (id: string, agent: string) => gateway<BoardAgentWork>(`${at(id)}/recruits/${encodeURIComponent(agent)}/work`),
  /** The path of the clone of one of the board's repositories (its id) on this machine, absolute; empty: Debussy's, in the instance's runtime. */
  designate: (id: string, path: string, repository: string) => gateway<BoardClone>(`${at(id)}/clone`, { method: "PUT", body: { path, repository } }),
  /** How many of the board's cards may work at once (0: no limit); this machine's, kept by the ledger. */
  capacity: (id: string, value: number, state = "") =>
    gateway<Schemas["CapacityView"]>(`${at(id)}/capacity`, { method: "PUT", body: state ? { value, state } : { value } }),
  /** A state paused, or resumed: no card is placed at it that was not there when it was paused (ADR 0037); this machine's, kept by the ledger. */
  pause: (id: string, state: string, paused: boolean) => gateway<Schemas["PauseView"]>(`${at(id)}/pause`, { method: "PUT", body: { state, paused } }),
  /** One of the board's presets applied at once (ADR 0053): its capacities and its states' pauses set together; answers the board. */
  applyPreset: (id: string, name: string) => gateway<BoardView>(`${at(id)}/preset`, { method: "PUT", body: { name } }),
  /** What waits for the Director on the board (the Card brick's route), and its tally, whatever its search: the ledger alone, read again and again. */
  awaiting: (id: string) => gateway<BoardAwaiting>("/api/cards/awaiting", { query: { board: id } }),
  /** What waits on the board, by reason, whatever its search: the ledger alone, read again and again. */
  waiting: (id: string) => gateway<Schemas["WaitingCards"]>(`/api/cards/board/${encodeURIComponent(id)}/waiting`),
  /** What the board has cost and delivered: the ledger alone, read when its fold is shown and on a slow tick, never with the cards. */
  /** The repository's quality over the board's cards (ADR 0072): read from the ledger, when its section opens. */
  quality: (id: string) => gateway<BoardQuality>(`/api/cards/board/${encodeURIComponent(id)}/quality`),
  /** What the board delivered, in clusters by theme (ADR 0111), narrowed by the board's search alone (the gateway has no agent here: a delivered card is no longer served): the ledger alone, read again when it moves. */
  delivered: (id: string, search = "") => gateway<BoardDelivered>(`/api/cards/board/${encodeURIComponent(id)}/delivered`, { query: { ...(search.trim() ? { q: search.trim() } : {}) } }),
  /** The release of each delivered card (T4): the first tag of the board's repository that holds its pull request's merge commit. Outside the ledger (GitHub, git): read on demand. */
  releases: (id: string) => gateway<BoardReleases>(`/api/cards/board/${encodeURIComponent(id)}/releases`),
  stats: (id: string) => gateway<BoardStats>(`/api/cards/board/${encodeURIComponent(id)}/stats`),
  /** A board's stays state by state over 30 days (ADR 0078, D11): a read of its own that replays every journal, asked once a page. */
  stays: (id: string) => gateway<BoardStays>(`/api/cards/board/${encodeURIComponent(id)}/stays`),
  /** The board's routines, each where it is: its last card, when it is due, what holds it back. The quota is read for it: apart from the cards. */
  routines: (id: string) => gateway<Schemas["Routines"]>(`${at(id)}/routines`),
  /** What watches the board: its task stewards and its stage stewards, each with its post, its status, its cost, its stewards and the cards each keeps (try n of N), its cards and its next due card (the ledger alone). */
  stewards: (id: string) => gateway<BoardStewards>(`${at(id)}/stewards`),
  /** A steward relieved now, by the Director, a reason required (the brick refuses it while it works or its post is off): a new session of its post, told what its former kept. `name`: which task steward. */
  relieveSteward: (id: string, post: string, reason: string, name = "") => gateway<Schemas["Told"]>(`${at(id)}/stewards/${encodeURIComponent(post)}/relieve`, { method: "POST", body: { reason, name } }),
  /** A post (`watch`, `stage:<state>`) switched off or on on this machine: what watches the board, as it is now. */
  switchSteward: (id: string, post: string, on: boolean) => gateway<BoardStewards>(`${at(id)}/stewards/${encodeURIComponent(post)}`, { method: "PUT", body: { on } }),
  /** The cards a routine opened, the most recent first, archived ones too (T1's filter), BOARD_ROUTINE_CARDS of them, and their total. */
  routineCards: (id: string, routine: string) => gateway<Schemas["CardListing"]>("/api/cards", { query: { board: id, routine, all: true, limit: BOARD_ROUTINE_CARDS } }),
  /** A routine's card opened now, whatever holds it back. */
  runRoutine: (id: string, routine: string) => gateway<Schemas["CardView"]>(`${at(id)}/routines/${encodeURIComponent(routine)}/run`, { method: "POST" }),
  /** A routine switched on or off on this machine: off, the pass opens none of its cards. */
  switchRoutine: (id: string, routine: string, on: boolean) => gateway<BoardRoutine>(`${at(id)}/routines/${encodeURIComponent(routine)}`, { method: "PUT", body: { on } }),
  /** The board's cards in its columns, each with the states it may go to; with `query`, those whose title, brief or number match it. */
  cards: (id: string, query = "", agent = "", lot = "") =>
    gateway<BoardCards>(`/api/cards/board/${encodeURIComponent(id)}`, { query: { ...(query.trim() ? { query: query.trim() } : {}), ...(agent ? { agent } : {}), ...(lot ? { lot } : {}) } }),
  /** What a card of this board and type would be tuned to by default, and the harnesses it may choose (ADR 0115): read when the form opens, and for the `harness` chosen, to say what it does not hold. */
  tuning: (board: string, type = "", harness = "") => gateway<Schemas["Tuned"]>("/api/cards/tuning", { query: { board, ...(type ? { type } : {}), ...(harness ? { harness } : {}) } }),
  /** Every board's cards not archived, counted by state: one light read of the ledger for the sidebar's bars. */
  counts: () => gateway<Schemas["CardCounts"]>("/api/cards/counts"),
  /** A card put on the board: it is born in its first state. */
  addCard: async (id: string, card: NewBoardCard) =>
    gateway<Schemas["CardView"]>("/api/cards", { method: "POST", body: { ...toBoardCardRequest(id, card), files: await Promise.all(card.files.map(toUpload)) } }),
  /** The Director's answer to a question on the card (`to`: its line), written to the journal and told to whom asked (ADR 0040). */
  answer: (card: number, reply: { kind: string; to: number; text: string }) => gateway<Schemas["Written"]>(`/api/cards/${card}/journal`, { method: "POST", body: reply }),
  /** An answer told again to its recipient, the journal unchanged (« Lui redire »). */
  retell: (card: number, line: number) => gateway<BoardTold>(`/api/cards/${card}/journal/${line}/retell`, { method: "POST", body: {} }),
  /** A card put in a lot of its board, or out of any (`to` empty): the card's own route, the board relays it (card 584); its view is not read. */
  setLot: (card: number, to: string) => gateway<unknown>(`/api/cards/${card}/lot`, { method: "POST", body: { to } }),
  /** A card relaunched: its handler asked where it is, or started when it has none. */
  relaunch: (card: number) => gateway<BoardTold>(`/api/cards/${card}/relaunch`, { method: "POST" }),
  /** One of the board's groups, of issues or of pull requests, set (a new one, or its filters): kept by the ledger, this machine's. */
  group: (id: string, f: BoardGroupForm) => gateway<Schemas["IssueGroups"]>(`${at(id)}/groups`, { method: "PUT", body: toBoardGroupRequest(f) }),
  /** One of the board's issue groups removed. */
  ungroup: (id: string, group: string) => gateway<Schemas["IssueGroups"]>(`${at(id)}/groups/${encodeURIComponent(group)}`, { method: "DELETE" }),
  /** One of the board's lots set (card 568): declared open, its goal changed, or landed (the Director's); answers its lots. */
  lot: (id: string, body: Schemas["SetLot"]) => gateway<Schemas["Lots"]>(`${at(id)}/lots`, { method: "PUT", body }),
  /** The conversation of a lot's steward, not archived, and whether there is a post and the lot landed (card 598): read, nothing deduced. */
  lotTalk: (id: string, lot: string) => gateway<Schemas["LotTalk"]>(`${at(id)}/lots/${encodeURIComponent(lot)}/conversations`),
  /** A message from the Director to the steward of a lot, in its one conversation (born at the first). */
  lotTell: (id: string, lot: string, text: string) => gateway<BoardTold>(`${at(id)}/lots/${encodeURIComponent(lot)}/conversations`, { method: "POST", body: { text } }),
  /** One of its lots removed (it must be empty). */
  unlot: (id: string, name: string) => gateway<Schemas["Lots"]>(`${at(id)}/lots/${encodeURIComponent(name)}`, { method: "DELETE" }),
  /** The issues of one of the board's groups (kept a minute by the module Git, anew when `fresh`; a read of its own, never polled), each with the card armed from it. */
  issues: (id: string, group: string, fresh = false) => gateway<BoardArmable>(`/api/cards/board/${encodeURIComponent(id)}/issues`, { query: { group, fresh: fresh ? 1 : undefined } }),
  /** A card armed from an issue of one of the board's groups: its title and text, the issue kept (409: it has its card, or left the group). */
  arm: (id: string, f: BoardArming) => gateway<Schemas["CardView"]>("/api/cards/arm", { method: "POST", body: toBoardArmRequest(id, f) }),
  /** The pull requests of one of the board's pull groups (kept a minute by the module Git, anew when `fresh`; never polled), each with the card that arms or holds it. */
  pulls: (id: string, group: string, fresh = false) => gateway<BoardPulls>(`/api/cards/board/${encodeURIComponent(id)}/pulls`, { query: { group, fresh: fresh ? 1 : undefined } }),
  /** One pull request read by its address (`#42`, `owner/name#42`, its URL): what it says and what arming it would meet, 404 when GitHub knows none. */
  pull: (id: string, address: string) => gateway<BoardPull>(`/api/cards/board/${encodeURIComponent(id)}/pull`, { query: { address } }),
  /** A card armed from a pull request, which it takes up where it stands (409: armed, held, a fork, closed or merged). */
  armPull: (id: string, address: string, type: string, brief: string, state = "") => gateway<Schemas["CardView"]>("/api/cards/arm", { method: "POST", body: boardPullRequest(id, address, type, brief, state) }),
  /** A card goes into the state `to`, if its board admits it; otherwise the gateway says why (409; 422 for a state it does not declare). */
});
