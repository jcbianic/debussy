// L'entrée de l'instance dans la barre latérale : son nom (ou « Debussy » quand il tourne nu), et un badge quand Debussy est en retard
// (la passerelle vérifie seule : il est là dès l'ouverture).
import { displayName, updateLag } from "../utils/instance";

export function useInstanceNav(): ComputedRef<NavItem> {
  const { about, update } = useInstance();
  return computed(() => {
    const behind = update.value?.behind.length ?? 0;
    const dev = about.value?.instance?.dev ? " (instance de dev)" : "";
    const hint = update.value && behind ? `${updateLag(update.value)} de Debussy en retard` : `Debussy ${about.value?.debussy ?? ""}${dev}`.trim();
    return { id: "instance", to: "/instance", match: "/instance", label: displayName(about.value), icon: "i-lucide-box", hint, badge: behind || undefined };
  });
}
