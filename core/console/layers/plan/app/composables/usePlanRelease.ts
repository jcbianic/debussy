// the region offers it only to the viewer the door says is the Director, and the plan refuses it to anyone else (DIRECTOR)
export function usePlanRelease(boards: MaybeRefOrGetter<string[]> = []) {
  const api = usePlanApi();
  const { busy, failure, run } = useAct();
  const { ready, plan: data, error, refresh } = usePlanRead(() => planReleaseCut(toValue(boards)));
  const { data: who } = useRead("plan-viewer", () => api.director().catch(() => null));

  const releases = computed(() => data.value?.releases ?? []);
  const viewer = computed(() => (who.value?.director ? (who.value.login ? `director:${who.value.login}` : "director") : ""));

  const create = (name: string, date: string) => run(async () => { await api.release({ name, date }); await refresh(); });
  const deliver = (key: string) => run(async () => { await api.change(key, { kind: "delivered" }); await refresh(); });

  return { ready, error, releases, viewer, busy, failure, create, deliver, refresh };
}
