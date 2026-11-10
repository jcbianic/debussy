// How many assignments there are, not archived (one light read: the listing of one agent carries its total), read again and again: the badge of
// the tab Affectations of the Observabilité page, on every tab of it. `null` until it is read.
export function useAssignmentCount(): ComputedRef<number | null> {
  const api = useAssignmentsApi();
  const { data } = usePolledRead("assignments:count", () => api.list({ limit: 1 }).then((l) => l.total));
  return computed(() => data.value ?? null);
}
