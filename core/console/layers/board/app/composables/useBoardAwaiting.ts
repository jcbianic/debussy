// The key is the one `useBoardNav` reads: one read, one timer.
export function useBoardAwaiting(): ComputedRef<number> {
  const api = useBoardsApi();
  const { data: counts } = browserReads(() => usePolledRead("boards-counts", () => api.counts().catch(() => null), { default: () => null }));
  return computed(() => boardAwaitingTotal(counts.value));
}
