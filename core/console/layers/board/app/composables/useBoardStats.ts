/** A board's figures, for the section that draws them: they change slowly and cost an aggregate of the ledger, so a read of their own on a slow
 *  tick, not the cards' tick, made once the section is seen, and so after those the page awaits before it is drawn. A section not seen yet finds
 *  those the page asked for last (useBoard). */
export function useBoardStats(board: () => string) {
  const reads = boardReads();
  const { data, ready } = usePolledRead(...readOf(() => reads.stats(board())), { ms: 60_000 });
  return { stats: computed<BoardStats | null>(() => data.value ?? null), ready };
}
