// The boards' entries in the sidebar: one per board defined (most instances have one), which opens its cards. Managing them (asking for
// one, those being created) is a page of the instance. It reads the list without a search (useBoardList, the same key as that page when
// nothing is searched) and keeps it fresh on every page, since the layout calls it.
export function useBoardNav(): ComputedRef<NavItem[]> {
  const { boards } = useBoardList();
  return computed(() => boardNavItems(boards.value));
}
