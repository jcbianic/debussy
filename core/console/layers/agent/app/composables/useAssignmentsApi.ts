// The gateway's relay for the Agent brick: a function per route, no rule. The shapes are in utils/assignments.ts. Only the brick's other
// composables call it; the pages go through them.
import type { AssignmentListing, AgentListing } from "../utils/assignments";

export const useAssignmentsApi = (gateway = useGateway()) => ({   // with the Director's session (ADR 0027)
  /** The assignments not archived, newest first, and how many there are. */
  list: (query: Record<string, string | number> = {}) => gateway<AssignmentListing>("/api/assignments", { query }),
  /** Every agent declared (the core's, the instance's), each with its assignments: files are read, so it is read once, never polled. */
  agents: () => gateway<AgentListing>("/api/agents"),
});
