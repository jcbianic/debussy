// The cards a routine opened, read when its panel is open: the 10 most recent of the board's, archived ones too, and the total (GET /cards?board&routine).
// Key `board-routine-cards-<board>-<routine>`; no routine, nothing read. Read again with the ledger (usePolledRead).

export function useBoardRoutineCards(board: MaybeRefOrGetter<string>, routine: MaybeRefOrGetter<string>) {
  const api = useBoardsApi();
  const on = () => !!toValue(routine);
  const read = usePolledRead(() => `board-routine-cards-${toValue(board)}-${toValue(routine)}`, () => (on() ? api.routineCards(toValue(board), toValue(routine)) : Promise.resolve(null)), { when: on, watch: [() => toValue(routine)] });
  const cards = computed(() => (on() ? read.data.value?.cards ?? [] : []));
  const total = computed(() => (on() ? read.data.value?.total ?? 0 : 0));
  const activity = computed(() => (on() ? read.data.value?.activity ?? {} : {}));
  const failure = computed(() => (read.error.value ? String(read.error.value) : ""));
  return { cards, total, activity, failure, refresh: read.refresh, ready: read.ready };
}
