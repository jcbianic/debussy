// The Observabilité page's tabs, read from the router (app/utils/observability.ts): the shell's, naming no brick. For its pages, and its
// entry in the sidebar.
import { OBSERVABILITY_NAV, observabilityTabs } from "~/utils/observability";

export function useObservabilityTabs(): ComputedRef<ReturnType<typeof observabilityTabs>> {
  const routes = useRouter().getRoutes();
  const tongue = useTongue();
  return computed(() => observabilityTabs(routes, tongue.value));   // follows the reader's language
}

export function useObservabilityNav(): ComputedRef<NavItem> {
  const { t } = useI18n();
  return computed(() => ({ ...OBSERVABILITY_NAV, label: t("shell.observability.label") }));
}
