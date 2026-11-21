// The instance's ceilings on the line (the cap on the jobs at once, the default timeout, the level that holds it, each with where it comes
// from and its bounds), read now and again every half minute (cheap), and set by the Director: what the gateway answers is the ceilings
// as they now are, kept as they are. A refusal keeps the gateway's French message in `failure`, and the ceilings as they were.
import type { SetQueueCeilings } from "../utils/queue.ts";

export function useQueueCeilings() {
  const api = useQueueApi();
  const { ready, data, error, refresh } = usePolledRead("queue-ceilings", () => api.ceilings(), { ms: 30_000 });
  const { busy, failure, run } = useAct();
  /** True when the gateway took it. */
  const set = (body: SetQueueCeilings) => run(async () => { data.value = await api.setCeilings(body); });
  /** Hands ceilings back to the environment's (else the default), by name: cap, timeout, hold_at. */
  const reset = (names: string[]) => set({ reset: names });
  /** The Director's pause of the line, and its lifting: what the gateway answers replaces the ceilings, as `set` does. */
  const pause = () => run(async () => { data.value = await api.pause(); });
  const resume = () => run(async () => { data.value = await api.resume(); });
  return { ready, ceilings: data, error, busy, failure, set, reset, pause, resume, refresh };
}
