// The machine's reads, each written once: its composable holds it, and the server asks it ahead: what it measures now for every page's header, which waits for it a moment only (plugins/first.server.ts), and both
// for the tab Machine (its meta's `reads`), which is not drawn without.
import type { HostPeriod } from "../utils/host";

export const hostReads = (api = useHostApi()) => ({
  now: () => ({ key: "host", fetch: () => api.now(), outside: true }),
  history: (period: HostPeriod) => ({ key: `host:history:${period}`, fetch: () => api.history(period) }),
});
