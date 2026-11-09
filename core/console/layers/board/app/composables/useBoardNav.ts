// The boards' entries in the sidebar: one per board defined (most instances have one), which opens its cards, with its cards spread by state.
// Managing them (asking for one, those being created) is a page of the instance. It reads the list without a search (useBoardList, the same
// key as that page when nothing is searched) and each board's cards (light, read again and again), and keeps them fresh on every page,
// since the layout calls it. A board whose cards cannot be read keeps a plain entry.
export function useBoardNav(): ComputedRef<NavItem[]> {
  const { boards } = useBoardList();
  const api = useBoardsApi();
  const { data: cards, refresh } = useAsyncData(
    () => `boards-pipelines:${boards.value.map((b) => b.id).join(",")}`,
    async () => Object.fromEntries((await Promise.all(boards.value.map(async (b) => [b.id, await api.cards(b.id).catch(() => null)] as const))).filter(([, c]) => c)) as Record<string, BoardCards>,
    { watch: [boards], default: () => ({}) },
  );
  usePolling(refresh, { key: "board-pipelines" });
  return computed(() => boardNavItems(boards.value, cards.value));
}
