// The reads the pages of the agents and of their assignments are drawn from, each written once: its composable holds it, and the page's meta asks it
// ahead (`reads`, useRead). Those of a tab that shows files, or the streams of its sessions, are waited for a moment only (`soon`).
import type { ConsoleRead } from "../../../../app/composables/useRead";
import { agentTab, agentVersion, costWindow, toCostsQuery, type AgentQuery, type AgentTab, type CostWindow } from "../utils/assignments";

export const agentReads = (api = useAssignmentsApi()) => ({
  list: () => ({ key: "agent-list", fetch: () => api.agents() }),
  agent: (id: string) => ({ key: `agent-${id}`, fetch: () => api.agent(id) }),
  /** A page of its own assignments; of one version's, if one is given (none open yet: `null`, which nobody asks). */
  missions: (id: string, at: { page: number; size: number }, version?: number | null) => ({
    key: `agent-missions-${id}-${at.page}-${at.size}${version === undefined ? "" : `-v${version}`}`,
    fetch: () => api.agentAssignments(id, { among: "own", limit: at.size, offset: (at.page - 1) * at.size, ...(version ? { version } : {}) }),
  }),
  usage: (id: string) => ({ key: `agent-skills-usage-${id}`, fetch: () => soon(api.skillUsage(id)), outside: true }),
  skills: (id: string) => ({ key: `agent-skills-catalogue-${id}`, fetch: () => soon(api.catalogue(id)), outside: true }),
  documents: (id: string) => ({ key: `agent-documents-${id}`, fetch: () => soon(api.documents(id)), outside: true }),
  costs: (id: string, window: CostWindow) => ({ key: `agent-costs-${id}-${window}`, fetch: () => api.costs(id, toCostsQuery(window)) }),
  assignments: (at: { page: number; size: number }) => ({ key: `assignments-${at.page}-${at.size}`, fetch: () => api.list({ limit: at.size, offset: (at.page - 1) * at.size }) }),
});

/** What the page of the agent `id` is drawn from at the address `query`: the agent, and what the tab it opens shows. */
export function agentPageReads(id: string, query: AgentQuery): ConsoleRead[] {
  const read = agentReads(), version = agentVersion(query);
  const shown: Partial<Record<AgentTab, () => ConsoleRead[]>> = {
    assignments: () => [read.missions(id, pageParams(query))],
    versions: () => (version ? [read.missions(id, pageParams(query), version)] : []),
    skills: () => [read.usage(id), read.skills(id)],
    documents: () => [read.documents(id)],
    costs: () => [read.costs(id, costWindow(query))],
  };
  return [read.agent(id), ...(shown[agentTab(query)]?.() ?? [])];
}
