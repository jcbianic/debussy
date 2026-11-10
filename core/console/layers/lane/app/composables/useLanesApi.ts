// The gateway's relay for the Lane brick: a function per route, no rule. The shapes are in utils/lanes.ts. Only the brick's other
// composables call it; the pages go through them.
import type { LaneDetail } from "../utils/lanes";

const at = (id: string) => `/api/lanes/${encodeURIComponent(id)}`;

export const useLanesApi = (gateway = useGateway()) => ({   // with the Director's session (ADR 0027)
  /** A lane with its journal and its type: cheap, read again and again. */
  detail: (id: string) => gateway<LaneDetail>(at(id)),
});
