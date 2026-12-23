export function useBoardNav(): ComputedRef<{ items: NavItem[]; apart: NavItem[] }> {
  const { boards } = useBoardList();
  const api = useBoardsApi();
  const tongue = useTongue();
  const { data: counts } = browserReads(() => usePolledRead("boards-counts", () => api.counts().catch(() => null), { ms: SHELL_MS, default: () => null }));   // the counts are read in the browser, and drawn there (RailLink): never the frame (card 596)
  return computed(() => boardNav(boards.value, counts.value, tongue.value));
}
