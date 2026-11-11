// The ceilings on the runs at once (the cap, where it comes from, its bounds), read again and again, and set by the Director: the cap
// asked is applied by the gateway to the next decision, so the badge's capacity is read again at once. A refusal keeps the gateway's
// French message in `failure`, and the cap as it was.
import type { SetCeilings } from "../utils/sessions";

export function useSessionCeilings() {
  const api = useSessionsApi();
  const { data, error, refresh } = usePolledRead("sessions-ceilings", () => api.ceilings());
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

  return { ceilings, error, busy, failure, set, reset, refresh };
}
