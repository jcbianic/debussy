// The providers the instance has added (card 463), shared under the key "account-providers": the header's card draws its quota from them
// (none added, no card), and the Accounts page lists them. Cheap, the ledger alone: read again every minute and after an act.
// `add` and `remove` are the Director's acts; `removeFailure` is what the gateway refused (a session of that provider runs: 409 RUNNING).
export function useAccountProviders() {
  const api = useAccountApi();
  const { data: providers, refresh, ready } = usePolledRead("account-providers", () => api.providers().catch(() => null), { default: () => null, ms: 60_000 });
  const adding = useAct();
  const add = (harness: string) => adding.run(async () => { await api.addProvider(harness); await refresh(); });
  const removing = useAct();
  const remove = (harness: string) => removing.run(async () => { await api.removeProvider(harness); await refresh(); });
  return { providers, reload: refresh, ready, add, adding: adding.busy, addFailure: adding.failure, remove, removing: removing.busy, removeFailure: removing.failure };
}
