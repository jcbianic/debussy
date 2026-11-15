// The gateway's relay for the Lane brick: a function per route, no rule. The shapes are in utils/lanes.ts. Only the brick's other
// composables call it; the pages go through them.
import type { Schemas } from "~/utils/gateway.gen";
import type { LaneBoardCards, LaneCard, LaneDetail, LaneListing, LaneRoster, LaneView, NewLaneRequest } from "../utils/lanes";

const at = (id: string) => `/api/lanes/${encodeURIComponent(id)}`;

export const useLanesApi = (gateway = useGateway()) => ({   // with the Director's session (ADR 0027)
  /** A board's lanes, newest first: those not archived, the archived ones too when `all`. */
  list: (board: string, all = false) => gateway<LaneListing>("/api/lanes", { query: { board, ...(all ? { all: "true" } : {}) } }),
  /** A lane with its journal, its type and where it can go: cheap, read again and again. */
  detail: (id: string) => gateway<LaneDetail>(at(id)),
  /** A lane opened: born in the first state of its type's path (409: the board declares no lane type, or the id is taken; 422: an id that could not name a branch). */
  open: (body: NewLaneRequest) => gateway<LaneView>("/api/lanes", { method: "POST", body }),
  /** Its state becomes `to` if its board admits it (409 with the board's reason otherwise, and on an archived lane). */
  setState: (id: string, to: string) => gateway<LaneView>(`${at(id)}/state`, { method: "POST", body: { to } }),
  /** The cards the lane holds, in the columns of its board: light, read again and again. */
  cards: (id: string) => gateway<LaneBoardCards>(`${at(id)}/cards`),
  /** The 200 newest cards of the board not archived, flat (the list's most): what the dialog offers, read when it opens, never polled. */
  candidates: (board: string) => gateway<{ cards: LaneCard[]; total: number }>("/api/cards", { query: { board, limit: "200" } }),
  /** Cards of its board join the lane, all or none (409: a card of another board, an archived one, one in another lane unless `move`). */
  join: (id: string, cards: number[], move: boolean) => gateway<LaneRoster>(`${at(id)}/join`, { method: "POST", body: { cards, move } }),
  /** Cards leave the lane (404: one it does not hold). */
  leave: (id: string, cards: number[]) => gateway<LaneRoster>(`${at(id)}/leave`, { method: "POST", body: { cards } }),
  /** A card moved to a state of its board, as on its board's page; its board refuses what it must (409). */
  moveCard: (card: number, to: string) => gateway<LaneCard>(`/api/cards/${card}/state`, { method: "POST", body: { to } }),
  /** A card's orchestrator asked where it is, as on its board's page. */
  relaunchCard: (card: number) => gateway<unknown>(`/api/cards/${card}/relaunch`, { method: "POST" }),
  /** A message to its orchestrator; the first one starts it when it has none (404 when its type declares none). */
  tell: (id: string, text: string, files: { name: string; data: string }[] = []) => gateway<Schemas["Told"]>(`${at(id)}/tell`, { method: "POST", body: { text, files } }),
  /** Archived, with the reason the Director gives, if any: out of the default lists, its state no longer changes. */
  archive: (id: string, reason: string) => gateway<LaneView>(`${at(id)}/archive`, { method: "POST", body: { reason } }),
});
