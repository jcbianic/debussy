// The releases: the plan read by release (the ledger alone, read again when it moves; the road's own poll at that cut), a release made from
// a name and an indicative date, and a ready one delivered. Delivering is the Director's act alone: the region offers it only to the viewer the
// door says is the Director, and the plan refuses it to anyone else (DIRECTOR). A delivered release leaves the read. A refusal is told.
export function usePlanRelease(boards: MaybeRefOrGetter<string[]> = []) {
  const api = usePlanApi();
  const { busy, failure, run } = useAct();
  const { ready, plan: data, error, refresh } = usePlanRead(() => planReleaseCut(toValue(boards)));
  const { data: who } = useRead("plan-viewer", () => api.director().catch(() => null));

  const releases = computed(() => data.value?.releases ?? []);
  /** Who is looking, as a party's key (`director`, `director:alice`), empty when the door does not say it is the Director. */
  const viewer = computed(() => (who.value?.director ? (who.value.login ? `director:${who.value.login}` : "director") : ""));

  /** A release made: last in the order, open. Whether it is made is what comes back. */
  const create = (name: string, date: string) => run(async () => { await api.release({ name, date }); await refresh(); });
  /** `key` delivered: it leaves the read. */
  const deliver = (key: string) => run(async () => { await api.change(key, { kind: "delivered" }); await refresh(); });

  return { ready, error, releases, viewer, busy, failure, create, deliver, refresh };
}
