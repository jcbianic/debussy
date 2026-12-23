export function usePlanRead(cut: MaybeRefOrGetter<PlanCut> = PLAN_PLAIN_CUT, ms?: number) {
  const api = usePlanApi();
  const { ready, data, error, refresh } = usePolledRead(...readOf(() => planReads(api).at(toValue(cut))), { ms });
  return { ready, plan: data, error, refresh };
}
