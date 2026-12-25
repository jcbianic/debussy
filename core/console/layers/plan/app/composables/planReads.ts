// The reads the pages of the plan are drawn from, each written once: its composable holds it, and the page's meta asks it ahead (`reads`, useRead).
import type { PlanCut } from "../utils/planAddress";

export const planReads = (api = usePlanApi()) => ({
  at: (cut: PlanCut) => ({ key: planReadKey(cut), fetch: () => api.read(cut) }),
  counts: () => ({ key: "plan-counts", fetch: () => api.counts() }),
  feature: (key: string) => ({ key: `plan:${key}`, fetch: () => api.read({ ...PLAN_PLAIN_CUT, scope: key }) }),
  team: () => ({ key: "plan-team", fetch: () => api.recruits() }),
  addressees: () => ({ key: "plan-addressees", fetch: () => soon(api.addressees()), outside: true }),
});
