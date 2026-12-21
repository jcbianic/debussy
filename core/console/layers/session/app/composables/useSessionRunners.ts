// the read is `outside` the ledger, so it is read at its period, every 10 s, and not on every change
export function useSessionRunners() {
  const api = useSessionsApi();
  const { data, error, refresh, ready } = usePolledRead("session-runners", () => api.runners(), { outside: true, ms: 10_000 });
  return { runners: computed(() => data.value ?? []), error, refresh, ready };
}
