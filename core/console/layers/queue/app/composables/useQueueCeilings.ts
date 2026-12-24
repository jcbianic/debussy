// a refusal keeps the gateway's French message in `failure`, and the ceilings as they were
import type { SetQueueCeilings } from "../utils/queue.ts";

export function useQueueCeilings(during?: () => boolean) {
  const api = useQueueApi();
  const { ready, data, error, refresh } = usePolledRead("queue-ceilings", () => api.ceilings(), { ms: 30_000, during });
  const { busy, failure, run } = useAct();
  const set = (body: SetQueueCeilings) => run(async () => { data.value = await api.setCeilings(body); });
  const reset = (names: string[]) => set({ reset: names });
  const pause = () => run(async () => { data.value = await api.pause(); });
  const resume = () => run(async () => { data.value = await api.resume(); });
  return { ready, ceilings: data, error, busy, failure, set, reset, pause, resume, refresh };
}
