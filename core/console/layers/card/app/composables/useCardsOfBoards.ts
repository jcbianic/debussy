// The cards of the given boards (`GET /cards?board=`, one call each, with their activity), shared under a key made of the boards and read again when the ledger
// moves. A board that does not answer is `failed` and the others are kept: no card listed for it is then no proof that it has none. The Home reads the instance's own
// board and its post boards this way, to draw their cards as threads (card 205, T5). `during`: when this caller polls it (the layout: while the Home is shown).
export function useCardsOfBoards(boards: () => readonly string[], during?: () => boolean) {
  const api = useCardsApi();
  const key = () => `cards-of:${boards().join(",")}`;
  const { ready, data, error, refresh } = usePolledRead(key, async () => {
    const asked = [...boards()];
    // 200 is the gateway's most: a thread open for long must not fall off a page of the newest.
    const answers = await Promise.allSettled(asked.map((board) => api.list({ board, limit: 200 })));
    return asked.map((board, i) => { const a = answers[i]!; return a.status === "fulfilled" ? { board, failed: false, listing: a.value } : { board, failed: true, listing: null }; });
  }, { during, watch: [boards] });
  return { ready, data, error, refresh };
}
