// One call for the boards' open cards and those that ended within `endedDays`, shared under a key made of the boards and read again when the ledger moves. When it fails, every board is
// `failed`: no card said of it is then no proof that it has none.
export function useCardsOfBoards(boards: () => readonly string[], endedDays: number, during?: () => boolean) {
  const api = useCardsApi();
  const key = () => `cards-of:${boards().join(",")}`;
  const { ready, data, error, refresh } = usePolledRead(key, async () => {
    const asked = [...boards()];
    if (!asked.length) return [];
    const said = await api.ofBoards(asked, endedDays).catch(() => null);
    return asked.map((board, i) => ({ board, failed: !said, cards: said?.[i]?.cards ?? [] }));
  }, { during, watch: [boards] });
  return { ready, data, error, refresh };
}
