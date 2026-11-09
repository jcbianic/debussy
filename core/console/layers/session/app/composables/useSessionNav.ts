// The Session brick's entry in the shell's sidebar, with its badge (the runs going) and its shortcut (g s). It reads the capacity
// (useSessionCapacity) and keeps it fresh on every page, since the layout calls it.
export function useSessionNav(): ComputedRef<NavItem> {
  const { capacity } = useSessionCapacity();
  return computed(() => {
    const running = capacity.value?.running ?? 0;
    return { id: "sessions", to: "/sessions", match: "/sessions", label: "Sessions", icon: "i-lucide-radar", hint: `${running} en cours`, badge: running, keys: ["g s"] };
  });
}
