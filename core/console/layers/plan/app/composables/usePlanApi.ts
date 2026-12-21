// The gateway's relay for the Plan brick: a function per route, no rule. The shapes are in utils/plan.ts. The boards a card can be armed
// on come from the board's own route (/boards), asked by this layer, never through the board layer. Only the brick's other composables call
// it; the pages and the regions go through them.
import type { Schemas } from "~/utils/gateway.gen";
import type { PlanAddressee, PlanArming, PlanRecruit, PlanTalkAim, PlanTalks, PlanTold, PlanChange, PlanChanged, PlanFeatureView, PlanIntake, PlanIssue, PlanIssues, PlanRelease, PlanView } from "../utils/plan";
import type { PlanCut } from "../utils/planAddress";
import { planNumber } from "../utils/plan";

export const usePlanApi = (gateway = useGateway()) => ({   // with the Director's session (ADR 0027)
  /** The plan at its default cut: its columns and the intakes still raw. The ledger alone, cheap: read again when it moves. */
  read: (cut?: PlanCut) => gateway<PlanView>("/api/plan", { query: cut ? { columns: cut.columns, rows: cut.rows, scope: cut.scope, ...(cut.boards.length && { board: cut.boards.join(",") }) } : {} }),
  /** The issues of the boards' groups still to take in, read on GitHub: only on opening or on demand (`fresh` asks it anew), never polled. */
  issues: (fresh = false, boards: readonly string[] = []) => gateway<PlanIssues>("/api/plan/issues", { query: { fresh, ...(boards.length && { board: boards.join(",") }) } }),
  /** An issue taken into the plan: a raw intake. */
  take: (issue: Pick<PlanIssue, "board" | "group" | "number">) => gateway<PlanIntake>("/api/plan/issues", { method: "POST", body: { board: issue.board, group: issue.group, number: issue.number } }),
  /** An idea typed in: a raw intake, no card is born. */
  idea: (body: { title: string; brief: string; board?: string }) => gateway<PlanIntake>("/api/plan/ideas", { method: "POST", body }),
  /** A feature made: a title and its destination, in no horizon until it is placed. */
  feature: (body: { title: string; destination: string }) => gateway<PlanFeatureView>("/api/plan/features", { method: "POST", body }),
  /** A release made: a name and an indicative date (`AAAA-MM-JJ`, or empty); filled by changes (`feature:N` filed) and delivered by the Director. */
  release: (body: { name: string; date: string }) => gateway<PlanRelease>("/api/plan/releases", { method: "POST", body }),
  /** Who the door says is looking: the console is the Director's, and says whether it is, and under which login. */
  director: () => gateway<Schemas["Director"]>("/api/director"),
  /** One decision on an intake or a feature (`feature:N`, placed or filed in a release; `release:N`, placed or delivered); answers the change that undoes it. */
  change: (key: string, change: PlanChange) => gateway<PlanChanged>("/api/plan/changes", { method: "POST", body: { key, change } }),
  /** The load of the board a ready intake would be armed on: read when the arming opens, never polled. */
  arming: (key: string) => gateway<PlanArming>(`/api/plan/intakes/${planNumber(key)}/arming`),
  /** A ready intake armed: its card is born. */
  arm: (key: string) => gateway<Schemas["CardView"]>(`/api/plan/intakes/${planNumber(key)}/arm`, { method: "POST" }),
  /** The Directors an intake may be addressed to (active logins): a file outside the ledger, read when the triage opens, never polled. */
  addressees: () => gateway<PlanAddressee[]>("/api/plan/addressees"),
  /** The agents of the plan's team (`recruits` of `plans/plan.toml`): their files are read, so not on every tick. */
  recruits: () => gateway<PlanRecruit[]>("/api/plan/recruits"),
  /** The conversations of a recruit about the plan, newest first, and how it is held to read: read when its conversation is shown. */
  talks: (agent: string) => gateway<PlanTalks>(`/api/plan/recruits/${encodeURIComponent(agent)}/conversations`),
  /** A message from the Director to a recruit about the plan (read-only), in the conversation `aim` names, a new one, or by default the newest not archived. */
  tell: (agent: string, text: string, aim: PlanTalkAim = {}) =>
    gateway<PlanTold>(`/api/plan/recruits/${encodeURIComponent(agent)}/conversations`, { method: "POST", body: { text, ...aim } }),
  /** The boards, with the types of card each knows: where an intake may be armed. Reads the boards' files, which the gateway's mark stamps. */
  boards: () => gateway<Pick<Schemas["BoardListing"], "boards">>("/api/boards", { query: { limit: 200 } }),
});
