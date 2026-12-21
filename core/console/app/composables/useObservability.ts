import { OBSERVABILITY_NAV, observabilityTabs } from "~/utils/observability";

export function useObservabilityTabs(): ComputedRef<ReturnType<typeof observabilityTabs>> {
  const routes = useRouter().getRoutes();
  const tongue = useTongue();
  return computed(() => observabilityTabs(routes, tongue.value));
}

export function useObservabilityNav(): ComputedRef<NavItem> {
  const { t } = useI18n();
  return computed(() => ({ ...OBSERVABILITY_NAV, label: t("shell.observability.label") }));
}
