// L'entrée de la brique Carte dans la barre latérale de la coque, avec son badge : le nombre de cartes. Elle lit la liste (useCardList,
// même clé que la page) et la garde fraîche sur toutes les pages, puisque le layout l'appelle.
export function useCardNav(): ComputedRef<NavItem> {
  const { total } = useCardList();
  return computed(() => ({ id: "cards", to: "/cards", match: "/cards", label: "Cartes", icon: "i-lucide-square-kanban", hint: `${total.value} carte(s)`, badge: total.value }));
}
