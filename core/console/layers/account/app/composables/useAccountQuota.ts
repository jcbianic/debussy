// The account's quota, shared under the key "account-quota" (the header's card and the Compte page both read it, one timer): read
// again every minute (cheap: the ledger and a small file); `look` asks the probe to read it again when it is stale (at most once per
// 30 min, the gateway decides), as the console opens; `measure` has it read now; `reload` reads it again (after an act on the account).
export function useAccountQuota(o: { look?: boolean } = {}) {
  const api = useAccountApi();
  const { data: quota, refresh } = useAsyncData("account-quota", () => api.quota().catch(() => null), { default: () => null });
  usePolling(refresh, { key: "account-quota", ms: 60_000 });
  if (o.look) onMounted(() => { api.probe().then((q) => { quota.value = q; }).catch(() => {}); });

  const act = useAct();
  const measure = () => act.run(async () => { quota.value = await api.probe(true); });
  return { quota, reload: refresh, measure, measuring: act.busy, measureFailure: act.failure };
}
