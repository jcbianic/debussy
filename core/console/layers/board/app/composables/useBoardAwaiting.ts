// How many cards await the Director on every board: the sum of the counts the sidebar already reads (`GET /cards/counts`, the same key as `useBoardNav`: one read, one timer), for the
// Home's badge on the rail and in the tab's title when the Home is not shown. 0 until the counts are read.
export function useBoardAwaiting(): ComputedRef<number> {
  const api = useBoardsApi();
  const { data: counts } = browserReads(() => usePolledRead("boards-counts", () => api.counts().catch(() => null), { default: () => null }));
  return computed(() => boardAwaitingTotal(counts.value));
}
