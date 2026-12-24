// The issues a routine may still take (card 670): the group it arms from, read on GitHub when its panel opens, never polled.
export function useBoardRoutineIssues(board: MaybeRefOrGetter<string>, group: MaybeRefOrGetter<string>) {
  const api = useBoardsApi();
  const read = useRead(() => `board-routine-issues-${toValue(board)}-${toValue(group)}`, () => api.issues(toValue(board), toValue(group)), { watch: [() => toValue(group)] });
  const left = computed(() => read.data.value?.left ?? null);
  const label = computed(() => read.data.value?.group.label ?? "");
  const failure = computed(() => (read.error.value ? String(read.error.value) : ""));
  return { left, label, failure, ready: readReady(read) };
}
