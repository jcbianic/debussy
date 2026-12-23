// One call for the boards, shared under a key made of them and read again when the ledger moves. When it fails, every board is `failed`: no card listed for it is then no proof that it has none.
export function useCardsOfBoards(boards: () => readonly string[], during?: () => boolean) {
  const api = useCardsApi();
  const key = () => `cards-of:${boards().join(",")}`;
  const { ready, data, error, refresh } = usePolledRead(key, async () => {
    const asked = [...boards()];
    if (!asked.length) return [];
    // 200 is the gateway's most: a thread open for long must not fall off a page of the newest.
    const listings = await api.ofBoards(asked, 200).catch(() => null);
    return asked.map((board, i) => ({ board, failed: !listings?.[i], listing: listings?.[i] ?? null }));
  }, { during, watch: [boards] });
  return { ready, data, error, refresh };
}
