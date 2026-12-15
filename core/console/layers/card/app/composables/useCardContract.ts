// A card's contract, for its region (ADR 0104): the grid the card's own read carries (`contract`, computed once by the core). It reads under the key the page reads
// (`card-<n>`, useCard): the same data and the same timer, not a request more. The region draws it as it comes and computes nothing.
export function useCardContract(id: Ref<string>) {
  const api = useCardsApi();
  const { data, error } = usePolledRead(() => `card-${id.value}`, () => api.detail(id.value), { watch: [id], fresh: true });
  const contract = computed(() => data.value?.contract ?? null);
  return { contract, error };
}
