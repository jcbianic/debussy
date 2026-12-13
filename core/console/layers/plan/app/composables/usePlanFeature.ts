// A feature's view: the plan read at the scope `feature:<id>` (the ledger alone, read again when it moves): the feature with its destination, its
// progress in intakes and its intakes, each with the state of its card. Nothing is written here.
export function usePlanFeature(key: MaybeRefOrGetter<string>) {
  const api = usePlanApi();
  const cut = () => ({ columns: "horizon", rows: "none", scope: toValue(key), boards: [] });
  const { ready, data, error, refresh } = usePolledRead(() => `plan:${toValue(key)}`, () => api.read(cut()));

  const feature = computed(() => data.value?.feature ?? null);
  const intakes = computed(() => feature.value?.intakes ?? []);
  const missing = computed(() => !feature.value && isNotFound(error.value));
  const { busy, failure, run } = useAct();
  /** `key` made to wait for exactly `by`: the plan reads again, where it says what is now armable. A refusal (a cycle, an armed intake) is told. */
  const block = async (key: string, by: string[]) => {
    const done = await run(async () => { await api.change(key, { kind: "blocked", by }); await refresh(); });
    if (!done) useToast().add({ title: failure.value, color: "error" });
    return done;
  };
  return { ready, error, feature, intakes, missing, refresh, block, busy };
}
