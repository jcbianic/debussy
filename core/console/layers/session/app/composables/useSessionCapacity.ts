// The gateway's capacity (the runs going against the cap), read again and again: enough to show the badge of the tab Sessions on every page. A page of a
// single session is enough: the capacity does not depend on the page asked for.
export function useSessionCapacity() {
  const api = useSessionsApi();
  const { data, error, refresh } = usePolledRead("sessions-capacity", () => api.list({ limit: 1 }));
  const capacity = computed(() => data.value?.capacity);
  return { capacity, error, refresh };
}
