export function usePlanFeature(key: MaybeRefOrGetter<string>) {
  const api = usePlanApi();
  const cut = () => ({ columns: "horizon", rows: "none", scope: toValue(key), boards: [] });
  const { ready, data, error, refresh } = usePolledRead(() => `plan:${toValue(key)}`, () => api.read(cut()));

  const feature = computed(() => data.value?.feature ?? null);
  const intakes = computed(() => feature.value?.intakes ?? []);
  const missing = computed(() => !feature.value && isNotFound(error.value));
  const { busy, failure, run } = useAct();
  const block = async (key: string, by: string[]) => {
    const done = await run(async () => { await api.change(key, { kind: "blocked", by }); await refresh(); });
    if (!done) useToast().add({ title: failure.value, color: "error" });
    return done;
  };
  return { ready, error, feature, intakes, missing, refresh, block, busy };
}
