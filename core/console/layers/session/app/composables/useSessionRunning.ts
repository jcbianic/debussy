export function useSessionRunning(): ComputedRef<{ count: number; title: string } | undefined> {
  const { t } = useI18n();
  const { capacity } = useSessionCapacity();
  return computed(() => { const n = capacity.value?.running; return n ? { count: n, title: t("session.runningCount", { n }) } : undefined; });
}
