// The gateway's relay for the Lane brick: a function per route, no rule. The shapes are in utils/lanes.ts. Only the brick's other
// composables call it; the pages go through them.
import type { Schemas } from "~/utils/gateway.gen";
import type { LaneDetail, LaneListing, LaneView, NewLaneRequest } from "../utils/lanes";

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
  /** A message to its orchestrator; the first one starts it when it has none (404 when its type declares none). */
  tell: (id: string, text: string) => gateway<Schemas["Told"]>(`${at(id)}/tell`, { method: "POST", body: { text } }),
  /** Archived, with the reason the Director gives, if any: out of the default lists, its state no longer changes. */
  archive: (id: string, reason: string) => gateway<LaneView>(`${at(id)}/archive`, { method: "POST", body: { reason } }),
});
