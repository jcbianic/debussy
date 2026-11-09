// The gateway's relay for the Host brick: a function per route, no rule. The shapes are in utils/host.ts.
import type { HostHistoryView, HostPeriod, HostView } from "../utils/host";

export const useHostApi = () => ({
  now: () => $fetch<HostView>("/api/host"),
  history: (period: HostPeriod) => $fetch<HostHistoryView>("/api/host/history", { query: { period } }),
});
