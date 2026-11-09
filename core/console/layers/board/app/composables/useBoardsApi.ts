// The gateway's relay for the Board brick: a function per route, no rule. The shapes are in utils/boards.ts. A board's cards go
// through the card's routes (/cards): the layer imports nothing from the Card layer. Only the brick's other composables call
// it; the pages go through them.
import type { Schemas } from "~/utils/gateway.gen";
import type { BoardCards, BoardClone, BoardDetail, BoardFile, BoardListing, BoardTold, BoardView, NewBoardCard } from "../utils/boards";

const at = (id: string) => `/api/boards/${encodeURIComponent(id)}`;

export const useBoardsApi = () => ({
  /** The boards, by id, and the files of the folder that are no boards (yet). */
  list: (q = "") => $fetch<BoardListing>("/api/boards", { query: { q, limit: 200 } }),
  /** A board as the ledger keeps it, with its clone and its sessions: cheap, read again and again. */
  detail: (id: string) => $fetch<BoardDetail>(at(id)),
  /** Its file beside its active definition: a read of the folder, done when it is shown, not on every tick. */
  file: (id: string) => $fetch<BoardFile>(`${at(id)}/file`),
  /** A board asked for: its author session starts in the instance's repository and writes its file. */
  create: (body: Schemas["NewBoard"]) => $fetch<BoardTold>("/api/boards", { method: "POST", body }),
  /** The whole definition replaced: checked, written to its file and adopted; a mistake changes nothing. */
  edit: (id: string, text: string) => $fetch<BoardView>(`${at(id)}/definition`, { method: "PUT", body: { text } }),
  /** A message to the board's master, started by the first. */
  tell: (id: string, text: string) => $fetch<BoardTold>(`${at(id)}/master`, { method: "POST", body: { text } }),
  /** The path of the board's clone on this machine, absolute; empty: Debussy's, in the instance's runtime. */
  designate: (id: string, path: string) => $fetch<BoardClone>(`${at(id)}/clone`, { method: "PUT", body: { path } }),
  /** The board's clone made where it belongs, if it is not there (`git clone` of its repository). */
  clone: (id: string) => $fetch<BoardClone>(`${at(id)}/clone`, { method: "POST" }),
  /** The board's cards in its columns, each with the states it may go to. */
  cards: (id: string) => $fetch<BoardCards>(`/api/cards/board/${encodeURIComponent(id)}`),
  /** A card put on the board: it is born in its first state. */
  addCard: (id: string, card: NewBoardCard) =>
    $fetch<Schemas["CardView"]>("/api/cards", { method: "POST", body: { title: card.title.trim(), brief: card.brief.trim(), board: id, type: card.type } }),
  /** A card relaunched: its orchestrator asked where it is, or started when it has none. */
  relaunch: (card: number) => $fetch<BoardTold>(`/api/cards/${card}/relaunch`, { method: "POST" }),
  /** A card goes into the state `to`, if its board admits it; otherwise the gateway says why (409; 422 for a state it does not declare). */
  move: (card: number, to: string) => $fetch<Schemas["CardView"]>(`/api/cards/${card}/state`, { method: "POST", body: { to } }),
});
