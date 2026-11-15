// The gateway's relay for the Agent brick: a function per route, no rule. The shapes are in utils/assignments.ts. Only the brick's other
// composables call it; the pages go through them.
import type { AgentCosts, AgentDetail, AgentListing, AgentTalk, AgentProposal, AssignmentListing, Learning } from "../utils/assignments";
import type { Schemas } from "~/utils/gateway.gen";

export const useAssignmentsApi = (gateway = useGateway()) => ({   // with the Director's session (ADR 0027)
  /** The assignments not archived, newest first, and how many there are. */
  list: (query: Record<string, string | number> = {}) => gateway<AssignmentListing>("/api/assignments", { query }),
  /** Every agent declared (the core's, the instance's), each with its assignments: files are read, so it is read once, never polled. */
  agents: () => gateway<AgentListing>("/api/agents"),
  /** One agent, its assignments and its versions: its file is read, so it is read once, never polled. */
  agent: (id: string) => gateway<AgentDetail>(`/api/agents/${encodeURIComponent(id)}`),
  /** What a session of the agent costs over a window (`since`, `until`: days; none: its last 30 days): on demand, when its window changes. */
  costs: (id: string, query: Record<string, string> = {}) => gateway<AgentCosts>(`/api/agents/${encodeURIComponent(id)}/costs`, { query }),
  /** The Director asks it to learn from the assignments `body` chooses: a learning born (409: nothing to read). */
  learn: (id: string, body: Learning) => gateway<Schemas["Told"]>(`/api/agents/${encodeURIComponent(id)}/learn`, { method: "POST", body }),
  /** A message from the Director to the agent, in the conversation `talk` names, a new one, or by default the newest not archived (ADR 0050). */
  talk: (id: string, text: string, talk: AgentTalk = {}, files: { name: string; data: string }[] = []) =>
    gateway<Schemas["Told"]>(`/api/agents/${encodeURIComponent(id)}/conversations`, { method: "POST", body: { text, files, ...talk } }),
  /** A conversation, by its session's id (the Session brick's route): its runs and its messages, light, read again while its panel is open. */
  conversation: (session: string) => gateway<Schemas["Detail"]>(`/api/sessions/${encodeURIComponent(session)}`, { query: { steps: 0 } }),
  /** What its runs said and did (dearer: read when a run starts or ends, and while one goes). */
  conversationTrace: (session: string) => gateway<Schemas["Trace"]>(`/api/sessions/${encodeURIComponent(session)}/trace`),
  /** The Director's decision on a proposal: accepted (its file written in the instance's repository) or refused (409: decided, or the
   * file changed since it was proposed). */
  decide: (id: string, proposal: number, accept: boolean) =>
    gateway<AgentProposal>(`/api/agents/${encodeURIComponent(id)}/proposals/${proposal}/${accept ? "accept" : "refuse"}`, { method: "POST" }),
});
