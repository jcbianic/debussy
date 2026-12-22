// The boards' entries in the sidebar: one per board defined (most instances have one), which opens its cards, with its cards spread by state.
// Managing them (asking for one, those being created) is a page of the instance. It reads the list without a search (useBoardList, the same
// key as that page when nothing is searched) and every board's cards counted by state (one light read of the ledger, GET /cards/counts),
// and keeps them fresh on every page, since the layout calls it. Until the counts are read, or when they cannot be, a board keeps a plain entry. `apart` is the boards this Director hid: out of the bar, still destinations of the palette and the shortcuts.
export function useBoardNav(): ComputedRef<{ items: NavItem[]; apart: NavItem[] }> {
  const { boards } = useBoardList();
  const api = useBoardsApi();
  const tongue = useTongue();
  const { data: counts } = browserReads(() => usePolledRead("boards-counts", () => api.counts().catch(() => null), { default: () => null }));   // the counts are read in the browser, and drawn there (RailLink): never the frame (card 596)
  return computed(() => boardNav(boards.value, counts.value, tongue.value));
}
