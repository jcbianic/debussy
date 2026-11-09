// The gateway's relay for the Host brick: a function per route, no rule. The shapes are in utils/host.ts.
import type { HostHistoryView, HostPeriod, HostView } from "../utils/host";

export const useHostApi = (gateway = useRequestFetch()) => ({   // during SSR, the browser's cookie goes along (ADR 0023)
  now: () => gateway<HostView>("/api/host"),
  history: (period: HostPeriod) => gateway<HostHistoryView>("/api/host/history", { query: { period } }),
});
