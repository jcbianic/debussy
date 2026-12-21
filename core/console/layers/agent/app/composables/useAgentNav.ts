export function useAgentNav(): ComputedRef<NavItem> {
  const { t } = useI18n();
  return computed(() => ({ id: "organisation", to: organisationPath(), match: organisationPath(), label: t("agent.agents"), icon: "i-lucide-network", keys: ["g a"] }));
}
