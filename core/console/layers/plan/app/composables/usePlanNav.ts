// The page Planification's entry in the shell's sidebar: what waits for the Director to arm, else what waits to be sorted, is its badge, and its shortcut is `g p`.
export function usePlanNav(): ComputedRef<NavItem> {
  const { t } = useI18n();
  const { plan } = usePlanRead();
  return computed(() => {
    const yours = plan.value?.yours?.length ?? 0;   // what waits for this Director to arm comes before what waits to be sorted
    const waiting = plan.value?.triage.length ?? 0;
    const base = { id: "plan", to: planPath(), match: planPath(), label: t("plan.nav.label"), icon: "i-lucide-list-checks", keys: ["g p"] };
    return yours > 0 ? { ...base, badge: yours, badgeTone: "warn" as const, badgeLabel: t("plan.nav.yours", { n: yours }) } : { ...base, ...(waiting > 0 && { badge: waiting }) };
  });
}
