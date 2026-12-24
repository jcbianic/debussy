// The key is the one `useBoardNav` reads: one read, one timer.
export function useBoardAwaiting(): ComputedRef<number> {
  const { data: counts } = usePolledRead(...readOf(boardReads().counts()), { ms: SHELL_MS });
  return computed(() => boardAwaitingTotal(counts.value ?? null));
}
