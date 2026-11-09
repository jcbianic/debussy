// The instance's entry in the sidebar: its name (or « Debussy » when it runs bare), its icon when it declares one, and a « dev » tag for a dev instance (and its commit under the name), a badge when
// Debussy is behind (the gateway checks on its own: it is there from the start).
import { displayName, instanceHint, instanceIconUrl, instanceTag } from "../utils/instance";

export function useInstanceNav(): ComputedRef<NavItem> {
  const { about, update } = useInstance();
  return computed(() => {
    const behind = update.value?.behind.length ?? 0;
    const hint = instanceHint(about.value, update.value);
    const image = instanceIconUrl(about.value?.instance) ?? undefined;
    return { id: "instance", to: "/instance", match: "/instance", label: displayName(about.value), icon: "i-lucide-box", image, hint, badge: behind || undefined, tag: instanceTag(about.value) };
  });
}
