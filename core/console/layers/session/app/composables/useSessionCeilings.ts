// the cap asked is applied by the gateway to the next decision, so the badge's capacity is read again at once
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
  const set = (cap: number) => send({ cap });
  const reset = () => send({ reset_cap: true });

  const setBudget = (budget_usd: number, period: Period) => send({ budget_usd, period });
  const clearBudget = () => send({ no_budget: true });

  return { ceilings, error, busy, failure, set, reset, setBudget, clearBudget, refresh };
}
