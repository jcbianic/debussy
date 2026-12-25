/** The last versions of a board's file (card 677): read when shown, and again when `changed` (the board's stamp) moves; never polled. */
export function useBoardVersions(board: MaybeRefOrGetter<string>, changed: MaybeRefOrGetter<string>) {
  const api = useBoardsApi();
  const { data, error, refresh } = useRead(() => `board-versions-${toValue(board)}`, () => api.versions(toValue(board)));
  watch(() => toValue(changed), () => void refresh());
  return { data, error };
}
