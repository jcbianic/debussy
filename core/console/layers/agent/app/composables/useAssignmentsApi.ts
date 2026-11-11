// The gateway's relay for the Agent brick: a function per route, no rule. The shapes are in utils/assignments.ts. Only the brick's other
// composables call it; the pages go through them.
import type { AgentDetail, AgentListing, AgentProposal, AssignmentListing, Learning } from "../utils/assignments";
import type { Schemas } from "~/utils/gateway.gen";

export const useAssignmentsApi = (gateway = useGateway()) => ({   // with the Director's session (ADR 0027)
  /** The assignments not archived, newest first, and how many there are. */
  list: (query: Record<string, string | number> = {}) => gateway<AssignmentListing>("/api/assignments", { query }),
  /** Every agent declared (the core's, the instance's), each with its assignments: files are read, so it is read once, never polled. */
  agents: () => gateway<AgentListing>("/api/agents"),
  /** One agent, its assignments and its versions: its file is read, so it is read once, never polled. */
  agent: (id: string) => gateway<AgentDetail>(`/api/agents/${encodeURIComponent(id)}`),
  /** The Director asks it to learn from the assignments `body` chooses: a learning born (409: nothing to read). */
  learn: (id: string, body: Learning) => gateway<Schemas["Told"]>(`/api/agents/${encodeURIComponent(id)}/learn`, { method: "POST", body }),
  /** The Director's decision on a proposal: accepted (its file written in the instance's repository) or refused (409: decided, or the
   * file changed since it was proposed). */
  decide: (id: string, proposal: number, accept: boolean) =>
    gateway<AgentProposal>(`/api/agents/${encodeURIComponent(id)}/proposals/${proposal}/${accept ? "accept" : "refuse"}`, { method: "POST" }),
});
