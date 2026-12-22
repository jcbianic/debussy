export function useAccountProviders() {
  const api = useAccountApi();
  const { data: providers, refresh, ready } = usePolledRead("account-providers", () => api.providers().catch(() => null), { default: () => null, ms: 60_000 });
  const adding = useAct();
  const add = (harness: string) => adding.run(async () => { await api.addProvider(harness); await refresh(); });
  const removing = useAct();
  const remove = (harness: string) => removing.run(async () => { await api.removeProvider(harness); await refresh(); });
  return { providers, reload: refresh, ready, add, adding: adding.busy, addFailure: adding.failure, remove, removing: removing.busy, removeFailure: removing.failure };
}
