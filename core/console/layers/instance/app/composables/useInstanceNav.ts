import { displayName, instanceHint, instanceIconUrl } from "../utils/instance";

export function useInstanceNav(): ComputedRef<NavItem> {
  const { about, update } = useInstance();
  const stamp = useInstanceIconStamp();
  const tongue = useTongue();
  return computed(() => {
    const behind = update.value?.behind.length ?? 0;
    const hint = instanceHint(about.value, update.value, tongue.value);
    const image = instanceIconUrl(about.value?.instance, stamp.value) ?? undefined;
    return { id: "instance", to: "/instance", match: "/instance", label: displayName(about.value), icon: "i-lucide-box", image, hint, framed: true, badge: behind || undefined, keys: ["g i"] };   // the version is the frame's: the server draws the line (card 596)
  });
}
