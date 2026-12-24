// The reads the pages of the sessions are drawn from, each written once: its composable holds it, and the page's meta asks it ahead (`reads`, useRead).
import type { TableState } from "../utils/sessions";

export const sessionReads = (api = useSessionsApi()) => ({
  table: (state: TableState) => ({ key: `session-table-${JSON.stringify(toListQuery(state))}`, fetch: () => api.list(toListQuery(state)) }),
  detail: (id: string) => ({ key: `session-${id}`, fetch: () => (id ? api.detail(id) : Promise.resolve(null)) }),   // no session: nothing is asked
  trace: (id: string) => ({ key: `session-trace-${id}`, fetch: () => (id ? api.trace(id) : Promise.resolve(null)), outside: true }),
  tree: (id: string) => ({ key: `session-tree-${id}`, fetch: () => api.tree(id) }),
  capacity: () => ({ key: "sessions-capacity", fetch: () => api.list({ limit: 1 }) }),
  ceilings: () => ({ key: "sessions-ceilings", fetch: () => api.ceilings() }),
});
