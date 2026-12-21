// Read by the key its page reads (`card-<id>`: one read). The rules are the brick's; here only the gesture and its refusal's why (ADR 0123).
export function useCardLot(id: MaybeRefOrGetter<string>) {
  const api = useCardsApi();
  const detail = usePolledRead(() => `card-${toValue(id)}`, () => api.detail(toValue(id)), { watch: [() => toValue(id)] });
  const lot = computed(() => detail.data.value?.lot ?? null);
  const board = computed(() => detail.data.value?.card.board ?? "");
  const open = computed(() => detail.data.value?.lots ?? []);
  const { busy, failure, run } = useAct();
  const set = (to: string) => run(async () => { await api.setLot(toValue(id), to); await detail.refresh(); });
  return { lot, board, open, busy, failure, set };
}
