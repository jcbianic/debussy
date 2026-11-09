// The machine's history over the chosen period, read when the period changes and again every 5 min (the pass records a sample
// every 5 min: reading it more often would show nothing new).
import type { HostPeriod } from "../utils/host";

export function useHostHistory(period: Ref<HostPeriod>) {
  const api = useHostApi();
  const asyncData = useAsyncData(computed(() => `host:history:${period.value}`), () => api.history(period.value), { watch: [period] });
  const { data: history, error, refresh } = asyncData;
  usePolling(refresh, { key: "host:history", ms: 300_000 });
  const ready = asyncData.then(() => undefined);
  return { ready, history, error };
}
