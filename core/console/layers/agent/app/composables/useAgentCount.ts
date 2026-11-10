// How many agents there are, not archived (one light read: the listing of one agent carries its total), read again and again: the badge of
// the tab Agents of the Observabilité page, on every tab of it. `null` until it is read.
export function useAgentCount(): ComputedRef<number | null> {
  const api = useAgentsApi();
  const { data } = usePolledRead("agents:count", () => api.list({ limit: 1 }).then((l) => l.total));
  return computed(() => data.value ?? null);
}
