// The gateway's relay for the Plan brick: a function per route, no rule. The shapes are in utils/plan.ts. The boards a card can be armed
// on come from the board's own route (/boards), asked by this layer, never through the board layer. Only the brick's other composables call
// it; the pages and the regions go through them.
import type { Schemas } from "~/utils/gateway.gen";
import type { PlanArming, PlanChange, PlanChanged, PlanFeatureView, PlanIntake, PlanIssue, PlanIssues, PlanView } from "../utils/plan";
import { planNumber } from "../utils/plan";

export const usePlanApi = (gateway = useGateway()) => ({   // with the Director's session (ADR 0027)
  /** The plan at its default cut: its columns and the intakes still raw. The ledger alone, cheap: read again when it moves. */
  read: (cut?: { columns: string; rows: string; scope: string }) => gateway<PlanView>("/api/plan", { query: { ...cut } }),
  /** The issues of the boards' groups still to take in, read on GitHub: only on opening or on demand (`fresh` asks it anew), never polled. */
  issues: (fresh = false) => gateway<PlanIssues>("/api/plan/issues", { query: { fresh } }),
  /** An issue taken into the plan: a raw intake. */
  take: (issue: Pick<PlanIssue, "board" | "group" | "number">) => gateway<PlanIntake>("/api/plan/issues", { method: "POST", body: { board: issue.board, group: issue.group, number: issue.number } }),
  /** An idea typed in: a raw intake, no card is born. */
  idea: (body: { title: string; brief: string }) => gateway<PlanIntake>("/api/plan/ideas", { method: "POST", body }),
  /** A feature made: a title and its destination, in no horizon until it is placed. */
  feature: (body: { title: string; destination: string }) => gateway<PlanFeatureView>("/api/plan/features", { method: "POST", body }),
  /** One decision on an intake or a feature (`feature:N`, which is only placed); answers the change that undoes it. */
  change: (key: string, change: PlanChange) => gateway<PlanChanged>("/api/plan/changes", { method: "POST", body: { key, change } }),
  /** The load of the board a ready intake would be armed on: read when the arming opens, never polled. */
  arming: (key: string) => gateway<PlanArming>(`/api/plan/intakes/${planNumber(key)}/arming`),
  /** A ready intake armed: its card is born. */
  arm: (key: string) => gateway<Schemas["CardView"]>(`/api/plan/intakes/${planNumber(key)}/arm`, { method: "POST" }),
  /** The boards, with the types of card each knows: where an intake may be armed. Reads the boards' files, so not on every tick. */
  boards: () => gateway<Pick<Schemas["BoardListing"], "boards">>("/api/boards", { query: { limit: 200 } }),
});
