// The key is the one `useBoardNav` reads: one read, one timer.
export function useBoardAwaiting(): ComputedRef<number> {
  const api = useBoardsApi();
  const { data: counts } = browserReads(() => usePolledRead("boards-counts", () => api.counts().catch(() => null), { ms: SHELL_MS, default: () => null }));
  return computed(() => boardAwaitingTotal(counts.value));
}
