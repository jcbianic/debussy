// The Card brick's entry in the shell's sidebar, with its badge: the number of cards. It reads the list (useCardList, the same key as
// the page) and keeps it fresh on every page, since the layout calls it.
export function useCardNav(): ComputedRef<NavItem> {
  const { total } = useCardList();
  return computed(() => ({ id: "cards", to: "/cards", match: "/cards", label: "Cartes", icon: "i-lucide-square-kanban", hint: `${total.value} carte(s)`, badge: total.value }));
}
