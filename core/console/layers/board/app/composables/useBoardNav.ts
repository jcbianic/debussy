// Les entrées des boards dans la barre latérale : une par board défini (la plupart des instances n'en ont qu'un), qui mène à sa page.
// Leur gestion (en demander un, ceux en création) est une page de l'instance. Elle lit la liste sans recherche (useBoardList, même clé que
// la page quand rien n'est cherché) et la garde fraîche sur toutes les pages, puisque le layout l'appelle.
import { boardNavItems } from "../utils/boards";

export function useBoardNav(): ComputedRef<NavItem[]> {
  const { boards } = useBoardList();
  return computed(() => boardNavItems(boards.value));
}
