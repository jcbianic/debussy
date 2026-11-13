// The Observabilité page's tabs, read from the router (app/utils/observability.ts): the shell's, naming no brick. For its pages, and its
// entry in the sidebar.
import { OBSERVABILITY_NAV, observabilityTabs } from "~/utils/observability";

export function useObservabilityTabs(): ReturnType<typeof observabilityTabs> {
  return observabilityTabs(useRouter().getRoutes());
}

export function useObservabilityNav(): ComputedRef<NavItem> {
  return computed(() => OBSERVABILITY_NAV);
}
