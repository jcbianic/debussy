// The gateway's relay for the Agent brick: a function per route, no rule. The shapes are in utils/agents.ts. Only the brick's other
// composables call it; the pages go through them.
import type { AgentListing } from "../utils/agents";

export const useAgentsApi = (gateway = useGateway()) => ({   // with the Director's session (ADR 0027)
  /** The agents not archived, newest first, and how many there are. */
  list: (query: Record<string, string | number> = {}) => gateway<AgentListing>("/api/agents", { query }),
});
