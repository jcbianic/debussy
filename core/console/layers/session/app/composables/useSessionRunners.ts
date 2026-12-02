// The runners of the register (the Hub's and the Directors' machines), read again and again for the region of Observabilité that shows them.
// A beat is kept in a file, not in the ledger (ADR 0106): the read is `outside` it, so it is read at its period and not on every change.
export function useSessionRunners() {
  const api = useSessionsApi();
  const { data, error, refresh, ready } = usePolledRead("session-runners", () => api.runners(), { outside: true });
  return { runners: computed(() => data.value ?? []), error, refresh, ready };
}
