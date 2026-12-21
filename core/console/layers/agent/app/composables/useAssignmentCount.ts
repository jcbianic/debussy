export function useAssignmentCount(during?: () => boolean): ComputedRef<number | null> {
  const api = useAssignmentsApi();
  const { data } = usePolledRead("assignments:count", () => api.list({ limit: 1 }).then((l) => l.total), { during });
  return computed(() => data.value ?? null);
}
