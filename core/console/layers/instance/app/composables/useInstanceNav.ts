// The instance's entry in the sidebar: its name (or « Debussy » when it runs bare), its icon when it declares one, and a badge when
// Debussy is behind (the gateway checks on its own: it is there from the start).
import { debussyVersion, displayName, instanceIconUrl, updateLag } from "../utils/instance";

export function useInstanceNav(): ComputedRef<NavItem> {
  const { about, update } = useInstance();
  return computed(() => {
    const behind = update.value?.behind.length ?? 0;
    const dev = about.value?.instance?.dev ? " (instance de dev)" : "";
    const hint = update.value && behind ? `${updateLag(update.value)} de Debussy en retard` : `Debussy ${about.value ? debussyVersion(about.value) : ""}${dev}`.trim();
    const image = instanceIconUrl(about.value?.instance) ?? undefined;
    return { id: "instance", to: "/instance", match: "/instance", label: displayName(about.value), icon: "i-lucide-box", image, hint, badge: behind || undefined };
  });
}
