// The account's quota, shared under the key "account-quota" (the header's card and the Compte page both read it, one timer): read
// again every minute (cheap: the ledger and a small file); `look` asks the probe to read it again when it is stale (at most once per
// 30 min, the gateway decides), as the console opens; `measure` has it read now; `reload` reads it again (after an act on the account).
import type { AccountPaceKind, AccountPaceMode } from "../utils/account";

export function useAccountQuota(o: { look?: boolean } = {}) {
  const api = useAccountApi();
  const { data: quota, refresh } = usePolledRead("account-quota", () => api.quota().catch(() => null), { default: () => null, ms: 60_000 });
  if (o.look) onMounted(() => { api.probe().then((q) => { quota.value = q; }).catch(() => {}); });

  const act = useAct();
  const measure = () => act.run(async () => { quota.value = await api.probe(true); });
  const pace = (mode: AccountPaceMode, kind: AccountPaceKind) => act.run(async () => { quota.value = await api.pace(mode, kind); });
  return { quota, reload: refresh, measure, measuring: act.busy, measureFailure: act.failure, pace };
}
