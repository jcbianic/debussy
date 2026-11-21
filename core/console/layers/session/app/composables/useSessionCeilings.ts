// The ceilings on the runs (the cap at once, where it comes from, its bounds; the budget over a period), read again every 30 s (settings, which
// the Director's own act replaces at once; what the budget has spent moves no faster than that matters), and set by the Director: the cap
// asked is applied by the gateway to the next decision, so the badge's capacity is read again at once. A refusal keeps the gateway's
// French message in `failure`, and the cap as it was.
import type { Period, SetCeilings } from "../utils/sessions";

export function useSessionCeilings() {
  const api = useSessionsApi();
  const { data, error, refresh } = usePolledRead("sessions-ceilings", () => api.ceilings(), { ms: 30_000 });
  const capacity = useSessionCapacity();
  const { busy, failure, run } = useAct();
  const ceilings = computed(() => data.value ?? undefined);

  const send = (body: SetCeilings) => run(async () => {
    data.value = await api.setCeilings(body);
    await capacity.refresh();
  });
  /** Sets the cap; true when the gateway took it. */
  const set = (cap: number) => send({ cap });
  /** Hands the cap back to the environment's (`DEBUSSY_CAP`, or the default). */
  const reset = () => send({ reset_cap: true });

  /** Sets the budget: dollars over a sliding period. */
  const setBudget = (budget_usd: number, period: Period) => send({ budget_usd, period });
  /** Lifts the budget. */
  const clearBudget = () => send({ no_budget: true });

  return { ceilings, error, busy, failure, set, reset, setBudget, clearBudget, refresh };
}
