export function useAssignmentList() {
  const api = useAssignmentsApi();
  const page = useListPage();
  const { at } = page;
  const { ready, data, error, refresh } = usePolledRead(...readOf(() => agentReads(api).assignments(at.value)), { fresh: true });   // its total brings the address's page back: never a kept one's
  const assignments = computed(() => data.value?.assignments ?? []);
  const total = computed(() => data.value?.total ?? 0);
  const bounds = page.bound(() => (data.value ? total.value : undefined));
  return { ready, data, assignments, total, bounds, at, show: page.show, resize: page.resize, error, refresh };
}
