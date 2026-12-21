// every 5 min: the pass records a sample that often, so reading more shows nothing new
import type { HostPeriod } from "../utils/host";

export function useHostHistory(period: Ref<HostPeriod>) {
  const api = useHostApi();
  const { ready, data: history, error } = usePolledRead(() => `host:history:${period.value}`, () => api.history(period.value), { watch: [period], ms: 300_000 });
  return { ready, history, error };
}
