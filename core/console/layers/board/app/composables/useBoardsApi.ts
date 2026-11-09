// The gateway's relay for the Board brick: a function per route, no rule. The shapes are in utils/boards.ts. A board's cards go
// through the card's routes (/cards): the layer imports nothing from the Card layer. Only the brick's other composables call
// it; the pages go through them.
import type { Schemas } from "~/utils/gateway.gen";
import type { BoardPreview, BoardArmable, BoardArming, BoardGroupForm, BoardCards, BoardClone, BoardDetail, BoardFile, BoardListing, BoardTold, BoardView, NewBoardCard } from "../utils/boards";

const at = (id: string) => `/api/boards/${encodeURIComponent(id)}`;

export const useBoardsApi = (gateway = useGateway()) => ({   // with the Director's session (ADR 0027)
  /** The boards, by id, and the files of the folder that are no boards (yet). */
  list: (q = "") => gateway<BoardListing>("/api/boards", { query: { q, limit: 200 } }),
  /** A board as the ledger keeps it, with its clone and its sessions: cheap, read again and again. */
  detail: (id: string) => gateway<BoardDetail>(at(id)),
  /** Its file beside its active definition: a read of the folder, done when it is shown, not on every tick. */
  file: (id: string) => gateway<BoardFile>(`${at(id)}/file`),
  /** A board asked for: its author session starts in the instance's repository and writes its file. */
  create: (body: Schemas["NewBoard"]) => gateway<BoardTold>("/api/boards", { method: "POST", body }),
  /** The whole definition replaced: checked, written to its file and adopted; a mistake changes nothing. */
  edit: (id: string, text: string) => gateway<BoardView>(`${at(id)}/definition`, { method: "PUT", body: { text } }),
  /** A message to the board's master, started by the first. */
  tell: (id: string, text: string) => gateway<BoardTold>(`${at(id)}/master`, { method: "POST", body: { text } }),
  /** The path of the board's clone on this machine, absolute; empty: Debussy's, in the instance's runtime. */
  designate: (id: string, path: string) => gateway<BoardClone>(`${at(id)}/clone`, { method: "PUT", body: { path } }),
  /** The board's clone made where it belongs, if it is not there (`git clone` of its repository). */
  clone: (id: string) => gateway<BoardClone>(`${at(id)}/clone`, { method: "POST" }),
  /** How many of the board's cards may work at once (0: no limit); this machine's, kept by the ledger. */
  capacity: (id: string, value: number) => gateway<Schemas["CapacityView"]>(`${at(id)}/capacity`, { method: "PUT", body: { value } }),
  /** What a capacity would do to the board's cards, nothing done: a read of the brick, never a rule of the console. */
  preview: (id: string, value: number) => gateway<BoardPreview>(`/api/cards/board/${encodeURIComponent(id)}/preview`, { query: { value } }),
  /** The board's cards in its columns, each with the states it may go to. */
  cards: (id: string) => gateway<BoardCards>(`/api/cards/board/${encodeURIComponent(id)}`),
  /** A card put on the board: it is born in its first state. */
  addCard: (id: string, card: NewBoardCard) =>
    gateway<Schemas["CardView"]>("/api/cards", { method: "POST", body: { title: card.title.trim(), brief: card.brief.trim(), board: id, type: card.type } }),
  /** A card relaunched: its orchestrator asked where it is, or started when it has none. */
  relaunch: (card: number) => gateway<BoardTold>(`/api/cards/${card}/relaunch`, { method: "POST" }),
  /** One of the board's issue groups set (a new one, or its filters): kept by the ledger, this machine's. */
  group: (id: string, f: BoardGroupForm) => gateway<Schemas["IssueGroups"]>(`${at(id)}/groups`, { method: "PUT", body: { ...f, id: f.id.trim(), label: f.label.trim() } }),
  /** One of the board's issue groups removed. */
  ungroup: (id: string, group: string) => gateway<Schemas["IssueGroups"]>(`${at(id)}/groups/${encodeURIComponent(group)}`, { method: "DELETE" }),
  /** The issues of one of the board's groups, read on GitHub now (a read of its own, never polled), each with the card armed from it. */
  issues: (id: string, group: string) => gateway<BoardArmable>(`/api/cards/board/${encodeURIComponent(id)}/issues`, { query: { group } }),
  /** A card armed from an issue of one of the board's groups: its title and text, the issue kept (409: it has its card, or left the group). */
  arm: (id: string, f: BoardArming) => gateway<Schemas["CardView"]>("/api/cards/arm", { method: "POST", body: toBoardArmRequest(id, f) }),
  /** A card goes into the state `to`, if its board admits it; otherwise the gateway says why (409; 422 for a state it does not declare). */
  move: (card: number, to: string) => gateway<Schemas["CardView"]>(`/api/cards/${card}/state`, { method: "POST", body: { to } }),
});
