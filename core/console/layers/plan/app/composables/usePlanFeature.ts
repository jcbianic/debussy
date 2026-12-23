export function usePlanFeature(key: MaybeRefOrGetter<string>) {
  const api = usePlanApi();
  const cut = () => ({ columns: "horizon", rows: "none", scope: toValue(key), boards: [] });
  const { ready: planReady, data, error, refresh } = usePolledRead(() => `plan:${toValue(key)}`, () => api.read(cut()));
  const boards = usePlanBoards();
  const ready = Promise.all([planReady, boards.ready]).then(() => undefined);

  const feature = computed(() => data.value?.feature ?? null);
  const intakes = computed(() => feature.value?.intakes ?? []);
  const missing = computed(() => !feature.value && isNotFound(error.value));
  const { busy, failure, run } = useAct();
  const label = useLabel();
  const { failed } = useNotify();
  const block = async (key: string, by: string[]) => {
    const done = await run(async () => { await api.change(key, { kind: "blocked", by }); await refresh(); });
    if (!done) failed(label(tk("plan.feature.blockRefused")), failure.value);
    return done;
  };
  return { ready, error, feature, intakes, looks: boards.looks, missing, refresh, block, busy };
}
