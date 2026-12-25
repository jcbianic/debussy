// The page Planification's entry in the shell's sidebar: what waits for the Director to arm, else what waits to be sorted, is its badge, and its shortcut is `g p`.
export function usePlanNav(): ComputedRef<NavItem> {
  const { t } = useI18n();
  const { data: counts } = usePolledRead(...readOf(planReads().counts()), { ms: SHELL_MS });
  return computed(() => {
    const { yours = 0, triage: waiting = 0 } = counts.value ?? {};
    const base = { id: "plan", to: planPath(), match: planPath(), label: t("plan.nav.label"), icon: "i-lucide-list-checks", keys: ["g p"] };
    return yours > 0 ? { ...base, badge: yours, badgeTone: "warn" as const, badgeLabel: t("plan.nav.yours", { n: yours }) } : { ...base, ...(waiting > 0 && { badge: waiting, badgeLabel: t("plan.nav.waiting", { n: waiting }) }) };
  });
}
