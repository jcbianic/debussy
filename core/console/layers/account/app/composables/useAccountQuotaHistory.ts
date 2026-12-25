import type { AccountQuotaPeriod } from "../utils/account";

export function useAccountQuotaHistory(period: Ref<AccountQuotaPeriod>) {
  const read = accountReads();
  const { ready, data: history } = usePolledRead(...readOf(() => read.history(period.value)), { watch: [period], ms: 300_000 });
  return { ready, history };
}
