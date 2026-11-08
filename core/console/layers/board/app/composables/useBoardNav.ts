// L'entrée de la brique Board dans la barre latérale, avec son badge : le nombre de boards. Elle lit la liste sans recherche (useBoardList,
// même clé que la page quand rien n'est cherché) et la garde fraîche sur toutes les pages, puisque le layout l'appelle.
export function useBoardNav(): ComputedRef<NavItem> {
  const { total } = useBoardList();
  return computed(() => ({ id: "boards", to: "/boards", match: "/boards", label: "Boards", icon: "i-lucide-kanban", hint: `${total.value} board(s)`, badge: total.value }));
}
