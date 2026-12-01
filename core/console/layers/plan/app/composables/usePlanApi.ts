// The gateway's relay for the Plan brick: a function per route, no rule. The shapes are in utils/plan.ts. The boards a card can be armed
// on come from the board's own route (/boards), asked by this layer, never through the board layer. Only the brick's other composables call
// it; the pages and the regions go through them.
import type { Schemas } from "~/utils/gateway.gen";
import type { PlanChange, PlanChanged, PlanIntake, PlanView } from "../utils/plan";

export const usePlanApi = (gateway = useGateway()) => ({   // with the Director's session (ADR 0027)
  /** The plan at its default cut: its columns and the intakes still raw. The ledger alone, cheap: read again when it moves. */
  read: () => gateway<PlanView>("/api/plan"),
  /** An idea typed in: a raw intake, no card is born. */
  idea: (body: { title: string; brief: string }) => gateway<PlanIntake>("/api/plan/ideas", { method: "POST", body }),
  /** One decision on an intake; answers the change that undoes it. */
  change: (key: string, change: PlanChange) => gateway<PlanChanged>("/api/plan/changes", { method: "POST", body: { key, change } }),
  /** The boards, with the types of card each knows: where an intake may be armed. Reads the boards' files, so not on every tick. */
  boards: () => gateway<Pick<Schemas["BoardListing"], "boards">>("/api/boards", { query: { limit: 200 } }),
});
