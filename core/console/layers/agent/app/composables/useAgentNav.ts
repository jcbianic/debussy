// The Agent brick's entry in the shell's sidebar: the Agents page, the agents the core and the instance declare, and its shortcut (g a).
export function useAgentNav(): ComputedRef<NavItem> {
  const { t } = useI18n();
  return computed(() => ({ id: "organisation", to: organisationPath(), match: organisationPath(), label: t("agent.agents"), icon: "i-lucide-network", keys: ["g a"] }));
}
