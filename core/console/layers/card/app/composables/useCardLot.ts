// A card's lot, the lot of its board that carries it (card 568, ADR 0123): read by the key its page reads (`card-<id>`: one read), changed through the one act, then read again.
// The rules are the brick's (an open lot of its board, the Director's lot his alone); here only the gesture and its refusal's why.
export function useCardLot(id: MaybeRefOrGetter<string>) {
  const api = useCardsApi();
  const detail = usePolledRead(() => `card-${toValue(id)}`, () => api.detail(toValue(id)), { watch: [() => toValue(id)] });
  const lot = computed(() => detail.data.value?.lot ?? null);
  const open = computed(() => detail.data.value?.lots ?? []);
  const { busy, failure, run } = useAct();
  /** Returns true when the lot is set (empty takes it away); otherwise the domain's why is in `failure`. */
  const set = (to: string) => run(async () => { await api.setLot(toValue(id), to); await detail.refresh(); });
  return { lot, open, busy, failure, set };
}
