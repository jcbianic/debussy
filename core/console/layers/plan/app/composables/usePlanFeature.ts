// A feature's view: the plan read at the scope `feature:<id>` (the ledger alone, read again when it moves): the feature with its destination, its
// progress in intakes and its intakes, each with the state of its card. Nothing is written here.
export function usePlanFeature(key: MaybeRefOrGetter<string>) {
  const api = usePlanApi();
  const cut = () => ({ columns: "horizon", rows: "none", scope: toValue(key) });
  const { ready, data, error, refresh } = usePolledRead(() => `plan:${toValue(key)}`, () => api.read(cut()));

  const feature = computed(() => data.value?.feature ?? null);
  const intakes = computed(() => feature.value?.intakes ?? []);
  const missing = computed(() => !feature.value && isNotFound(error.value));
  return { ready, error, feature, intakes, missing, refresh };
}
