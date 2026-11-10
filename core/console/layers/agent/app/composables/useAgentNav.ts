// The Agent brick's entry in the shell's sidebar: the Organisation page, the agents the core and the instance declare, and its shortcut (g a).
export function useAgentNav(): ComputedRef<NavItem> {
  return computed(() => ({ id: "organisation", to: "/organisation", match: "/organisation", label: "Organisation", icon: "i-lucide-network", keys: ["g a"] }));
}
