// The gateway's relay for the Agent brick: a function per route, no rule. The shapes are in utils/agents.ts. Only the brick's other
// composables call it; the pages go through them.
import type { AgentListing, RoleListing } from "../utils/agents";

export const useAgentsApi = (gateway = useGateway()) => ({   // with the Director's session (ADR 0027)
  /** The agents not archived, newest first, and how many there are. */
  list: (query: Record<string, string | number> = {}) => gateway<AgentListing>("/api/agents", { query }),
  /** Every role declared (the core's, the instance's), each with its agents: files are read, so it is read once, never polled. */
  roles: () => gateway<RoleListing>("/api/roles"),
});
