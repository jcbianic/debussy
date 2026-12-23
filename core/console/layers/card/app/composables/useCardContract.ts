// Reads under the key the page reads (`card-<n>`, useCard): the same data and the same timer, not a request more.
export function useCardContract(id: Ref<string>) {
  const api = useCardsApi();
  const { data, error } = usePolledRead(() => `card-${id.value}`, () => api.detail(id.value), { watch: [id], fresh: true });
  const contract = computed(() => data.value?.contract ?? null);
  return { contract, read: computed(() => !!data.value), error };
}
