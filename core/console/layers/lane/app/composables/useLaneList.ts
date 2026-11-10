// A board's lanes, newest first, read again and again: those not archived, the archived ones too when `all`.
export function useLaneList(board: Ref<string>, all: Ref<boolean>) {
  const api = useLanesApi();
  const { ready, data, error, refresh } = usePolledRead(() => `lanes:${board.value}:${all.value}`, () => api.list(board.value, all.value), { watch: [board, all] });
  const lanes = computed(() => data.value?.lanes ?? []);
  /** What opening a lane here takes, which the brick computes: the board's lane types (the first is the default), the lanes that can be a destination. */
  const types = computed(() => data.value?.types ?? []);
  const destinations = computed(() => data.value?.destinations ?? []);
  return { ready, lanes, types, destinations, error, refresh };
}
