// The assignments not archived, newest first, one page of them (the one the address says), read again and again.
export function useAssignmentList() {
  const api = useAssignmentsApi();
  const page = useListPage();
  const { at } = page;
  const { ready, data, error, refresh } = usePolledRead("assignments", () => api.list({ limit: at.value.size, offset: (at.value.page - 1) * at.value.size }), { watch: [at], fresh: true });   // its total brings the address's page back: never a kept one's
  const assignments = computed(() => data.value?.assignments ?? []);
  const total = computed(() => data.value?.total ?? 0);
  const bounds = page.bound(() => (data.value ? total.value : undefined));
  return { ready, data, assignments, total, bounds, at, show: page.show, resize: page.resize, error, refresh };
}
