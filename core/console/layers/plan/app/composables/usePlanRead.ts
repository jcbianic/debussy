export function usePlanRead(cut: MaybeRefOrGetter<PlanCut> = PLAN_PLAIN_CUT, ms?: number) {
  const api = usePlanApi();
  const { ready, data, error, refresh } = usePolledRead(() => planReadKey(toValue(cut)), () => api.read(toValue(cut)), { ms });
  return { ready, plan: data, error, refresh };
}
