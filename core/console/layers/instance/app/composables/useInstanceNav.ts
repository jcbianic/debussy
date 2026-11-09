// The instance's entry in the sidebar: its name (or « Debussy » when it runs bare), and a badge when Debussy is behind (the gateway
// checks on its own: it is there from the start).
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
