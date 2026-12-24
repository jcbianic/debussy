// the boards a card can be armed on come from the board's own route (/boards), asked by this layer, never through the board layer
import type { Schemas } from "~/utils/gateway.gen";
import type { PlanAddressee, PlanArming, PlanRecruit, PlanTalkAim, PlanTalks, PlanTold, PlanChange, PlanChanged, PlanFeatureView, PlanIntake, PlanIssue, PlanIssues, PlanRelease, PlanView } from "../utils/plan";
import type { PlanCut } from "../utils/planAddress";
import { planNumber } from "../utils/plan";

export const usePlanApi = (gateway = useGateway()) => ({   // with the Director's session (ADR 0027)
  read: (cut?: PlanCut) => gateway<PlanView>("/api/plan", { query: cut ? { columns: cut.columns, rows: cut.rows, scope: cut.scope, ...(cut.boards.length && { board: cut.boards.join(",") }) } : {} }),
  counts: () => gateway<Schemas["PlanCounts"]>("/api/plan/counts"),
  /** The issues of the boards' groups still to take in, read on GitHub: only on opening or on demand (`fresh` asks it anew), never polled. */
  issues: (fresh = false, boards: readonly string[] = []) => gateway<PlanIssues>("/api/plan/issues", { query: { fresh, ...(boards.length && { board: boards.join(",") }) } }),
  take: (issue: Pick<PlanIssue, "board" | "group" | "number">) => gateway<PlanIntake>("/api/plan/issues", { method: "POST", body: { board: issue.board, group: issue.group, number: issue.number } }),
  idea: (body: { title: string; brief: string; board?: string }) => gateway<PlanIntake>("/api/plan/ideas", { method: "POST", body }),
  /** A feature made: a title and its destination, in no horizon until it is placed. */
  feature: (body: { title: string; destination: string }) => gateway<PlanFeatureView>("/api/plan/features", { method: "POST", body }),
  release: (body: { name: string; date: string }) => gateway<PlanRelease>("/api/plan/releases", { method: "POST", body }),
  director: () => gateway<Schemas["Director"]>("/api/director"),
  change: (key: string, change: PlanChange) => gateway<PlanChanged>("/api/plan/changes", { method: "POST", body: { key, change } }),
  /** The load of the board a ready intake would be armed on: read when the arming opens, never polled. */
  arming: (key: string) => gateway<PlanArming>(`/api/plan/intakes/${planNumber(key)}/arming`),
  arm: (key: string) => gateway<Schemas["CardView"]>(`/api/plan/intakes/${planNumber(key)}/arm`, { method: "POST" }),
  /** The Directors an intake may be addressed to (active logins): a file outside the ledger, read when the triage opens, never polled. */
  addressees: () => gateway<PlanAddressee[]>("/api/plan/addressees"),
  recruits: () => gateway<PlanRecruit[]>("/api/plan/recruits"),
  talks: (agent: string) => gateway<PlanTalks>(`/api/plan/recruits/${encodeURIComponent(agent)}/conversations`),
  /** A message from the Director to a recruit about the plan (read-only), in the conversation `aim` names, a new one, or by default the newest not archived. */
  tell: (agent: string, text: string, aim: PlanTalkAim = {}) =>
    gateway<PlanTold>(`/api/plan/recruits/${encodeURIComponent(agent)}/conversations`, { method: "POST", body: { text, ...aim } }),
  /** The boards, with their look and the types of card each knows: where an intake may be armed. Reads the boards' files, which the gateway's mark stamps. */
  boards: () => gateway<Schemas["BoardListing"]>("/api/boards", { query: { q: "", limit: 200 } }),
});
