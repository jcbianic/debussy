// The Board brick's entry in the sidebar, with its badge: the number of boards. It reads the list without a search (useBoardList, the same
// key as the page when nothing is searched) and keeps it fresh on every page, since the layout calls it.
export function useBoardNav(): ComputedRef<NavItem> {
  const { total } = useBoardList();
  return computed(() => ({ id: "boards", to: "/boards", match: "/boards", label: "Boards", icon: "i-lucide-kanban", hint: `${total.value} board(s)`, badge: total.value }));
}
