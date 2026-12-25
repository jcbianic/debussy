/** The last versions of a board's file (card 677): read when shown, again when `changed` (the board's stamp) moves and when a publication of
 *  the draft ends (a gesture moves the stamp at once, its commit reaches the history only then); never polled. */
export function useBoardVersions(board: MaybeRefOrGetter<string>, changed: MaybeRefOrGetter<string>) {
  const api = useBoardsApi();
  const { data, error, refresh } = useRead(() => `board-versions-${toValue(board)}`, () => api.versions(toValue(board)));
  const { published } = useDraftLink();
  watch([() => toValue(changed), published], () => void refresh());
  return { data, error };
}
