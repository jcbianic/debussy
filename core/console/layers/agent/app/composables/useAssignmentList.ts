// The assignments not archived, newest first (200 at most for now), read again and again.
export function useAssignmentList() {
  const api = useAssignmentsApi();
  const { ready, data, error, refresh } = usePolledRead("assignments", () => api.list({ limit: 200 }));
  const assignments = computed(() => data.value?.assignments ?? []);
  const total = computed(() => data.value?.total ?? 0);
  return { ready, data, assignments, total, error, refresh };
}
