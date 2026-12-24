// `error` is set when the last read failed: no line is then no proof that there is no board.
export function useCardStats(during?: () => boolean) {
  const api = useCardsApi();
  const { ready, data, error, refresh } = usePolledRead(...readOf(cardReads(api).stats()), { during });
  const lines = computed(() => data.value?.boards);
  return { ready, data, lines, error, refresh };
}
