// L'entrée de l'instance dans la barre latérale : son nom (ou « Debussy » quand il tourne nu), et un badge quand une vérification a
// trouvé des versions plus récentes.
import { displayName } from "../utils/instance";

export function useInstanceNav(): ComputedRef<NavItem> {
  const { about, update } = useInstance();
  return computed(() => {
    const behind = update.value?.behind.length ?? 0;
    const hint = behind ? `${behind} version(s) de Debussy en retard` : `Debussy ${about.value?.debussy ?? ""}`.trim();
    return { id: "instance", to: "/instance", match: "/instance", label: displayName(about.value), icon: "i-lucide-box", hint, badge: behind || undefined };
  });
}
