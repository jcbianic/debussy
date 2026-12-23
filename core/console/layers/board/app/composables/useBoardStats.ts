/** A board's figures, for the section that draws them: they change slowly and cost an aggregate of the ledger, so a read of their own on a slow
 *  tick, not the cards' tick, made once the section is seen, and so after those the page awaits before it is drawn. */
export function useBoardStats(board: () => string) {
  const api = useBoardsApi();
  const { data, ready } = usePolledRead(() => `board-stats-${board()}`, () => api.stats(board()), { watch: [board], ms: 60_000 });
  return { stats: computed<BoardStats | null>(() => data.value ?? null), ready };
}
