export function usePlanRead(cut: MaybeRefOrGetter<PlanCut> = PLAN_PLAIN_CUT) {
  const api = usePlanApi();
  const { ready, data, error, refresh } = usePolledRead(() => planReadKey(toValue(cut)), () => api.read(toValue(cut)));
  return { ready, plan: data, error, refresh };
}
