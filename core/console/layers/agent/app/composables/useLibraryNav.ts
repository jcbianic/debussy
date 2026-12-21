export function useLibraryNav(): ComputedRef<NavItem> {
  const { t } = useI18n();
  return computed(() => ({ id: "library", to: "/library/skills", match: "/library", label: t("agent.libraryPage.title"), icon: "i-lucide-library", keys: ["g k"] }));
}
