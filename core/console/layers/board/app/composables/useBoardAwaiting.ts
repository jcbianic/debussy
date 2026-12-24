/** How many cards wait for the Director, undefined until it is read. The key is the one `useBoardNav` reads: one read, one timer. */
export function useBoardAwaiting(): ComputedRef<number | undefined> {
  const { data: counts } = usePolledRead(...readOf(boardReads().counts()), { ms: SHELL_MS });
  return computed(() => (counts.value ? boardAwaitingTotal(counts.value) : undefined));
}
