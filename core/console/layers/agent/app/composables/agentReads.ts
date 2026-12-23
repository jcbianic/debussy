// The reads the pages of the agents and of their assignments are drawn from, each written once: its composable holds it, and the page's meta asks it
// ahead (`reads`, useRead).
export const agentReads = (api = useAssignmentsApi()) => ({
  list: () => ({ key: "agent-list", fetch: () => api.agents() }),
  agent: (id: string) => ({ key: `agent-${id}`, fetch: () => api.agent(id) }),
  /** A page of its own assignments; of one version's, if one is given (none open yet: `null`, which nobody asks). */
  missions: (id: string, at: { page: number; size: number }, version?: number | null) => ({
    key: `agent-missions-${id}-${at.page}-${at.size}${version === undefined ? "" : `-v${version}`}`,
    fetch: () => api.agentAssignments(id, { among: "own", limit: at.size, offset: (at.page - 1) * at.size, ...(version ? { version } : {}) }),
  }),
  assignments: (at: { page: number; size: number }) => ({ key: `assignments-${at.page}-${at.size}`, fetch: () => api.list({ limit: at.size, offset: (at.page - 1) * at.size }) }),
});
