import type { AccountQuotaPeriod } from "../utils/account";

export function useAccountQuotaHistory(period: Ref<AccountQuotaPeriod>) {
  const api = useAccountApi();
  const { ready, data: history } = usePolledRead(() => `account-quota:history:${period.value}`, () => api.history(period.value), { watch: [period], ms: 300_000 });
  return { ready, history };
}
