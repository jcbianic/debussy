// PROTOTYPE: the Organisation page's entry in the sidebar, while it is a prototype (pages/prototype/organisation/).
export function useAgentProtoNav(): ComputedRef<NavItem> {
  return computed(() => ({ id: "organisation", to: "/prototype/organisation", match: "/prototype/organisation", label: "Organisation", icon: "i-lucide-network", tag: "proto" }));
}
