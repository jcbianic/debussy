// The machine's history over the chosen period, read when the period changes and again every 5 min (the pass records a sample
// every 5 min: reading it more often would show nothing new).
import type { HostPeriod } from "../utils/host";

export function useHostHistory(period: Ref<HostPeriod>) {
  const api = useHostApi();
  const { ready, data: history, error } = usePolledRead(() => `host:history:${period.value}`, () => api.history(period.value), { watch: [period], ms: 300_000 });
  return { ready, history, error };
}
