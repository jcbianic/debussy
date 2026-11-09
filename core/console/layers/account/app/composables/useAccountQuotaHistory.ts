// The quota's history over the chosen period, read when the period changes and again every 5 min (the pass keeps a reading per slot
// of 5 min: reading it more often would show nothing new).
import type { AccountQuotaPeriod } from "../utils/account";

export function useAccountQuotaHistory(period: Ref<AccountQuotaPeriod>) {
  const api = useAccountApi();
  const { ready, data: history } = usePolledRead(() => `account-quota:history:${period.value}`, () => api.history(period.value), { watch: [period], ms: 300_000 });
  return { ready, history };
}
