import type { Schemas } from "~/utils/gateway.gen";
import type { JournalPage } from "~/utils/journal";
import type { BoardQuality } from "../utils/boardQuality";
import type { BoardStewards } from "../utils/boardStewards";
import type { BoardConversation, BoardRecruit, BoardRecruitable, BoardTalks, BoardRecruitTalk, BoardTalk, BoardAgentWork } from "../utils/boardTeam";
import type { BoardArmable, BoardArming, BoardGroupForm } from "../utils/boardArming";
import type { BoardPull, BoardPulls } from "../utils/boardArmPull";
import type { BoardCards, BoardClone, BoardDetail, BoardFile, BoardListing, BoardRemoval, BoardTold, BoardView, BoardChecked, NewBoardCard } from "../utils/boards";
import type { BoardOffer } from "../utils/boardLibrary";
import type { BoardStats } from "../utils/boardStats";
import type { BoardDelivered, BoardReleases } from "../utils/boardDelivered";
import { BOARD_ROUTINE_CARDS, type BoardRoutine } from "../utils/boardRoutines";
import type { BoardAwaiting } from "../utils/boardWaiting";
import type { BoardVersionsView } from "../utils/boardVersions";
const at = (id: string) => `/api/boards/${encodeURIComponent(id)}`;

export const useBoardsApi = (gateway = useGateway()) => ({   // with the Director's session (ADR 0027)
  list: (q = "") => gateway<BoardListing>("/api/boards", { query: { q, limit: 200 } }),
  /** Lines of the whole journal, as the Network page asks them (useBoardDay). */
  journal: (query: Record<string, string | number>) => gateway<JournalPage>("/api/journal", { query }),
  /** What the runs of a UTC day called, each under its agent. */
  calls: (day: string) => gateway<Schemas["AgentCalls"][]>("/api/assignments/calls", { query: { day } }),
  /** The boards the sources offer: their files are read in the copies, so once, never polled. */
  offers: () => gateway<BoardOffer[]>("/api/library/boards"),
  detail: (id: string) => gateway<BoardDetail>(at(id)),
  file: (id: string) => gateway<BoardFile>(`${at(id)}/file`),
  /** The last versions of the board's file, read by git (card 677): when the mode is shown, never polled. */
  versions: (id: string) => gateway<BoardVersionsView>(`${at(id)}/versions`),
  removal: (id: string) => gateway<BoardRemoval>(`${at(id)}/removal`),
  /** The board put out of the calling Director's sidebar (the others' stay): it runs as before, nothing answers (204). A Director with a login only. */
  hide: (id: string) => gateway<unknown>(`${at(id)}/hidden`, { method: "PUT" }),
  show: (id: string) => gateway<unknown>(`${at(id)}/hidden`, { method: "DELETE" }),
  remove: (id: string) => gateway<BoardRemoval>(at(id), { method: "DELETE" }),
  create: async (body: Omit<Schemas["NewBoard"], "files">, files: File[] = []) => gateway<BoardTold>("/api/boards", { method: "POST", body: { ...body, ...(files.length ? { files: await Promise.all(files.map(toUpload)) } : {}) } }),
  /** A draft read as a board, without saving it: its workflow to draw, or its first mistake (422). */
  check: (text: string) => gateway<BoardChecked>("/api/boards/check", { method: "POST", body: { text } }),
  edit: (id: string, text: string) => gateway<BoardView>(`${at(id)}/definition`, { method: "PUT", body: { text } }),
  describe: (id: string, body: Schemas["Describe"]) => gateway<BoardView>(at(id), { method: "PATCH", body }),
  /** Its steward's conversations, archived ones too, newest first: read when its thread opens (the detail only tallies them). */
  stewardTalks: (id: string) => gateway<BoardConversation[]>(`${at(id)}/steward`),
  tell: (id: string, text: string, talk: BoardTalk = {}, files: { name: string; data: string }[] = []) => gateway<BoardTold>(`${at(id)}/steward`, { method: "POST", body: { text, files, ...talk } }),
  /** A conversation with the steward closed by its outcome, `done` or `dropped` (ADR 0092), by its assignment's key: its sessions are archived, its name is free. */
  closeSteward: (key: string, outcome: "done" | "dropped") => gateway<Schemas["AssignmentView"]>(`/api/assignments/${encodeURIComponent(key)}/close`, { method: "POST", body: { outcome } }),
  askType: async (id: string, body: Omit<Schemas["NewType"], "files">, files: File[] = []) => gateway<BoardTold>(`${at(id)}/types`, { method: "POST", body: { ...body, ...(files.length ? { files: await Promise.all(files.map(toUpload)) } : {}) } }),
  /** The agents that hold a post of the board, its head first: their files are read, so it is read once, never polled. */
  recruits: (id: string) => gateway<BoardRecruit[]>(`${at(id)}/recruits`),
  /** The agents the board could recruit (declared by the instance, not of its team): read when the Director opens the list. */
  recruitable: (id: string) => gateway<BoardRecruitable[]>(`${at(id)}/recruitable`),
  recruitInto: (id: string, agent: string, post = "") => gateway<BoardView>(`${at(id)}/recruits`, { method: "POST", body: post ? { agent, post } : { agent } }),
  dismiss: (id: string, agent: string) => gateway<BoardView>(`${at(id)}/recruits/${encodeURIComponent(agent)}`, { method: "DELETE" }),
  recruitTalks: (id: string, agent: string) => gateway<BoardTalks>(`${at(id)}/recruits/${encodeURIComponent(agent)}/conversations`),
  /** A message from the Director to a recruit about this board (read-only, at its place), in the conversation `talk` names, a new one, or by default the newest not archived (ADR 0050). */
  recruitTell: (id: string, agent: string, text: string, talk: BoardRecruitTalk = {}) =>
    gateway<BoardTold>(`${at(id)}/recruits/${encodeURIComponent(agent)}/conversations`, { method: "POST", body: { text, ...talk } }),
  agentWork: (id: string, agent: string) => gateway<BoardAgentWork>(`${at(id)}/recruits/${encodeURIComponent(agent)}/work`),
  designate: (id: string, path: string, repository: string) => gateway<BoardClone>(`${at(id)}/clone`, { method: "PUT", body: { path, repository } }),
  capacity: (id: string, value: number, state = "") =>
    gateway<Schemas["CapacityView"]>(`${at(id)}/capacity`, { method: "PUT", body: state ? { value, state } : { value } }),
  /** A state paused, or resumed: no card is placed at it that was not there when it was paused (ADR 0037); this machine's, kept by the ledger. */
  pause: (id: string, state: string, paused: boolean) => gateway<Schemas["PauseView"]>(`${at(id)}/pause`, { method: "PUT", body: { state, paused } }),
  /** One of the board's presets applied at once (ADR 0053): its capacities and its states' pauses set together; answers the board. */
  applyPreset: (id: string, name: string) => gateway<BoardView>(`${at(id)}/preset`, { method: "PUT", body: { name } }),
  awaiting: (id: string) => gateway<BoardAwaiting>("/api/cards/awaiting", { query: { board: id } }),
  waiting: (id: string) => gateway<Schemas["WaitingCards"]>(`/api/cards/board/${encodeURIComponent(id)}/waiting`),
  /** What the board has cost and delivered: the ledger alone, read when its fold is shown and on a slow tick, never with the cards. */
  /** The repository's quality over the board's cards (ADR 0072): read from the ledger, when its section opens. */
  quality: (id: string) => gateway<BoardQuality>(`/api/cards/board/${encodeURIComponent(id)}/quality`),
  /** What the board delivered, in clusters by theme (ADR 0111), narrowed by the board's search alone (the gateway has no agent here: a delivered card is no longer served): the ledger alone, read again when it moves. */
  delivered: (id: string, search = "") => gateway<BoardDelivered>(`/api/cards/board/${encodeURIComponent(id)}/delivered`, { query: { ...(search.trim() ? { q: search.trim() } : {}) } }),
  releases: (id: string) => gateway<BoardReleases>(`/api/cards/board/${encodeURIComponent(id)}/releases`),
  stats: (id: string) => gateway<BoardStats>(`/api/cards/board/${encodeURIComponent(id)}/stats`),
  /** A board's stays state by state over 30 days (ADR 0078, D11): a read of its own that replays every journal, asked once a page. */
  stays: (id: string) => gateway<BoardStays>(`/api/cards/board/${encodeURIComponent(id)}/stays`),
  routines: (id: string) => gateway<Schemas["Routines"]>(`${at(id)}/routines`),
  stewards: (id: string) => gateway<BoardStewards>(`${at(id)}/stewards`),
  relieveSteward: (id: string, post: string, reason: string, name = "") => gateway<Schemas["Told"]>(`${at(id)}/stewards/${encodeURIComponent(post)}/relieve`, { method: "POST", body: { reason, name } }),
  switchSteward: (id: string, post: string, on: boolean) => gateway<BoardStewards>(`${at(id)}/stewards/${encodeURIComponent(post)}`, { method: "PUT", body: { on } }),
  routineCards: (id: string, routine: string) => gateway<Schemas["CardListing"]>("/api/cards", { query: { board: id, routine, all: true, limit: BOARD_ROUTINE_CARDS } }),
  runRoutine: (id: string, routine: string) => gateway<Schemas["CardView"]>(`${at(id)}/routines/${encodeURIComponent(routine)}/run`, { method: "POST" }),
  switchRoutine: (id: string, routine: string, on: boolean) => gateway<BoardRoutine>(`${at(id)}/routines/${encodeURIComponent(routine)}`, { method: "PUT", body: { on } }),
  cards: (id: string, query = "", agent = "", lot = "") =>
    gateway<BoardCards>(`/api/cards/board/${encodeURIComponent(id)}`, { query: { ...(query.trim() ? { query: query.trim() } : {}), ...(agent ? { agent } : {}), ...(lot ? { lot } : {}) } }),
  /** What a card of this board and type would be tuned to by default, and the harnesses it may choose (ADR 0115): read when the form opens, and for the `harness` chosen, to say what it does not hold. */
  tuning: (board: string, type = "", harness = "") => gateway<Schemas["Tuned"]>("/api/cards/tuning", { query: { board, ...(type ? { type } : {}), ...(harness ? { harness } : {}) } }),
  /** Every board's cards not archived, counted by state: one light read of the ledger for the sidebar's bars. */
  counts: () => gateway<Schemas["CardCounts"]>("/api/cards/counts"),
  addCard: async (id: string, card: NewBoardCard) =>
    gateway<Schemas["CardView"]>("/api/cards", { method: "POST", body: { ...toBoardCardRequest(id, card), files: await Promise.all(card.files.map(toUpload)) } }),
  /** The Director's answer to a question on the card (`to`: its line), written to the journal and told to whom asked (ADR 0040). */
  answer: (card: number, reply: { kind: string; to: number; text: string }) => gateway<Schemas["Written"]>(`/api/cards/${card}/journal`, { method: "POST", body: reply }),
  retell: (card: number, line: number) => gateway<BoardTold>(`/api/cards/${card}/journal/${line}/retell`, { method: "POST", body: {} }),
  setLot: (card: number, to: string) => gateway<unknown>(`/api/cards/${card}/lot`, { method: "POST", body: { to } }),
  relaunch: (card: number) => gateway<BoardTold>(`/api/cards/${card}/relaunch`, { method: "POST" }),
  group: (id: string, f: BoardGroupForm) => gateway<Schemas["IssueGroups"]>(`${at(id)}/groups`, { method: "PUT", body: toBoardGroupRequest(f) }),
  ungroup: (id: string, group: string) => gateway<Schemas["IssueGroups"]>(`${at(id)}/groups/${encodeURIComponent(group)}`, { method: "DELETE" }),
  lot: (id: string, body: Schemas["SetLot"]) => gateway<Schemas["Lots"]>(`${at(id)}/lots`, { method: "PUT", body }),
  /** One of its lots under another name (card 663): the same lot. */
  renameLot: (id: string, lot: string, to: string) => gateway<Schemas["Lots"]>(`${at(id)}/lots/${encodeURIComponent(lot)}/rename`, { method: "POST", body: { to } }),
  /** The conversations of a lot's steward, archived ones too, newest first, and whether there is a post (card 598): read, nothing deduced. */
  lotTalk: (id: string, lot: string) => gateway<Schemas["LotTalk"]>(`${at(id)}/lots/${encodeURIComponent(lot)}/conversations`),
  /** A message from the Director to the steward of a lot: in the conversation `talk` names, a new one, or (nothing said) the newest, born at the first. */
  lotTell: (id: string, lot: string, text: string, talk: BoardTalk = {}) => gateway<BoardTold>(`${at(id)}/lots/${encodeURIComponent(lot)}/conversations`, { method: "POST", body: { text, ...talk } }),
  /** One of its lots removed (it must be empty). */
  unlot: (id: string, name: string) => gateway<Schemas["Lots"]>(`${at(id)}/lots/${encodeURIComponent(name)}`, { method: "DELETE" }),
  /** The issues of one of the board's groups (kept a minute by the module Git, anew when `fresh`; a read of its own, never polled), each with the card armed from it. */
  issues: (id: string, group: string, fresh = false) => gateway<BoardArmable>(`/api/cards/board/${encodeURIComponent(id)}/issues`, { query: { group, fresh: fresh ? 1 : undefined } }),
  arm: (id: string, f: BoardArming) => gateway<Schemas["CardView"]>("/api/cards/arm", { method: "POST", body: toBoardArmRequest(id, f) }),
  /** The pull requests of one of the board's pull groups (kept a minute by the module Git, anew when `fresh`; never polled), each with the card that arms or holds it. */
  pulls: (id: string, group: string, fresh = false) => gateway<BoardPulls>(`/api/cards/board/${encodeURIComponent(id)}/pulls`, { query: { group, fresh: fresh ? 1 : undefined } }),
  pull: (id: string, address: string) => gateway<BoardPull>(`/api/cards/board/${encodeURIComponent(id)}/pull`, { query: { address } }),
  armPull: (id: string, address: string, type: string, brief: string, state = "") => gateway<Schemas["CardView"]>("/api/cards/arm", { method: "POST", body: boardPullRequest(id, address, type, brief, state) }),
  /** A card goes into the state `to`, if its board admits it; otherwise the gateway says why (409; 422 for a state it does not declare). */
});
