// The gateway's relay for the Lane brick: a function per route, no rule. The shapes are in utils/lanes.ts. Only the brick's other
// composables call it; the pages go through them.
import type { LaneDetail, LaneListing, LaneView, NewLaneRequest } from "../utils/lanes";

const at = (id: string) => `/api/lanes/${encodeURIComponent(id)}`;

export const useLanesApi = (gateway = useGateway()) => ({   // with the Director's session (ADR 0027)
  /** A board's lanes, newest first. */
  list: (board: string) => gateway<LaneListing>("/api/lanes", { query: { board } }),
  /** A lane with its journal and its type: cheap, read again and again. */
  detail: (id: string) => gateway<LaneDetail>(at(id)),
  /** A lane opened: born in the first state of its type's path (409: the board declares no lane type, or the id is taken; 422: an id that could not name a branch). */
  open: (body: NewLaneRequest) => gateway<LaneView>("/api/lanes", { method: "POST", body }),
});
