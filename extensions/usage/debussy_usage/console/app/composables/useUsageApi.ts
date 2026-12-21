import type { UsageAnalysis, UsageDigest } from "../utils/usage.ts";

export const useUsageApi = (gateway = useGateway()) => ({   // with the Director's session (ADR 0027)
  /** Read on demand, never polled. */
  digest: (days: number) => gateway<UsageDigest>("/api/usage/digest", { query: { days } }),
  clear: () => gateway("/api/usage/events", { method: "DELETE" }),
  analyse: (body: UsageAnalysis) => gateway<{ card: number }>("/api/usage/analyses", { method: "POST", body }),
});
