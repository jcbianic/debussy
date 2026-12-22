// Read by the key its page reads (`card-<id>`: one read). A link belongs to the card that waits: it is taken off there, whichever end the page is.
export function useCardDependencies(card: MaybeRefOrGetter<string>) {
  const api = useCardsApi();
  const detail = usePolledRead(() => `card-${toValue(card)}`, () => api.detail(toValue(card)), { watch: [() => toValue(card)] });
  const waits = computed(() => detail.data.value?.blocked_by ?? []);
  const frees = computed(() => detail.data.value?.blocks ?? []);
  const { busy, failure, run } = useAct();
  const off = (waiting: string | number, by: string | number) => run(async () => { await api.unblock(waiting, Number(by)); await detail.refresh(); });
  return { waits, frees, busy, failure, off };
}
