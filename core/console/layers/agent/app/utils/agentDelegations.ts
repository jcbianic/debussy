// The butterfly of an agent's delegations, without Vue or Nuxt (card 194): which partner lines it draws, folded or not, and the bar's
// scale. The domain merged and sorted the partners (`Assignments.delegations`); this only decides how many the summary shows.
import type { Schemas } from "~/utils/gateway.gen";

export type AgentDelegations = Schemas["AgentDelegations"];
export type DelegationPartner = AgentDelegations["partners"][number];
export type Side = "given" | "received";

/** Lines shown while folded, and the number of partners from which the rest folds (8 or fewer: all, no « + N autres »). */
export const SHOWN = 7;
export const FOLD_OVER = 8;

/** The partners drawn: all of them when they are 8 or fewer, when `open`, or when the `picked` one is folded away (so a chosen line is
 * never hidden); else the first 7. `hidden` is how many the fold keeps back, `foldable` whether the summary offers to fold at all, and
 * `max` the largest bar over all the partners (folded or not), so that a bar's width does not change with the fold. */
export function agentDelegationRows(partners: DelegationPartner[], open: boolean, picked = "") {
  const foldable = partners.length > FOLD_OVER;
  const pickedAt = partners.findIndex((p) => p.agent === picked);
  const all = open || !foldable || pickedAt >= SHOWN;
  return {
    rows: all ? partners : partners.slice(0, SHOWN),
    hidden: foldable ? partners.length - SHOWN : 0,
    foldable,
    open: all,
    max: Math.max(1, ...partners.map((p) => Math.max(p.given, p.received))),
  };
}
