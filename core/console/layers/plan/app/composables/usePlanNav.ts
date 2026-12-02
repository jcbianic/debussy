// The page Planification's entry in the shell's sidebar: what waits to be sorted is its badge, and its shortcut is `g p`.
export function usePlanNav(): ComputedRef<NavItem> {
  const { t } = useI18n();
  const { plan } = usePlanRead();
  return computed(() => {
    const waiting = plan.value?.triage.length ?? 0;
    return { id: "plan", to: planPath(), match: planPath(), label: t("plan.nav.label"), icon: "i-lucide-list-checks", keys: ["g p"], ...(waiting > 0 && { badge: waiting }) };
  });
}
