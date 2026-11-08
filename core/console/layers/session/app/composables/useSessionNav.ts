// L'entrée de la brique Session dans la barre latérale de la coque, avec son badge : les runs en cours. Elle lit la capacité
// (useSessionCapacity) et la garde fraîche sur toutes les pages, puisque le layout l'appelle.
export function useSessionNav(): ComputedRef<NavItem> {
  const { capacity } = useSessionCapacity();
  return computed(() => {
    const running = capacity.value?.running ?? 0;
    return { id: "sessions", to: "/sessions", match: "/sessions", label: "Sessions", icon: "i-lucide-radar", hint: `${running} en cours`, badge: running };
  });
}
