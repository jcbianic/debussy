// The gateway's relay for the usage extension: a function per route, no rule. The shapes are in utils/usage.ts.
import type { UsageAnalysis, UsageDigest } from "../utils/usage.ts";

export const useUsageApi = (gateway = useGateway()) => ({   // with the Director's session (ADR 0027)
  /** The last `days` days said in Markdown: read on demand, never polled. */
  digest: (days: number) => gateway<UsageDigest>("/api/usage/digest", { query: { days } }),
  /** « Effacer »: the whole trace. */
  clear: () => gateway("/api/usage/events", { method: "DELETE" }),
  /** « Analyser »: a card on the configured board with `markdown` joined to its brief. */
  analyse: (body: UsageAnalysis) => gateway<{ card: number }>("/api/usage/analyses", { method: "POST", body }),
});
