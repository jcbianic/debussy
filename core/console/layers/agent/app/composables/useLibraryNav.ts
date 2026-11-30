// The page Library's entry in the shell's sidebar (ADR 0077, ADR 0088): what the instance pulled from its sources and what is its own (skills
// today), and its shortcut (g k). Lit on a skill's page too (`/library/skills/<name>`).
export function useLibraryNav(): ComputedRef<NavItem> {
  const { t } = useI18n();
  return computed(() => ({ id: "library", to: "/library/skills", match: "/library", label: t("agent.libraryPage.title"), icon: "i-lucide-library", keys: ["g k"] }));
}
