import type { HostHistoryView, HostPeriod, HostView } from "../utils/host";

export const useHostApi = (gateway = useGateway()) => ({   // with the Director's session (ADR 0027)
  now: () => gateway<HostView>("/api/host"),
  history: (period: HostPeriod) => gateway<HostHistoryView>("/api/host/history", { query: { period } }),
});
