export function usePlanRead(cut: MaybeRefOrGetter<PlanCut> = PLAN_PLAIN_CUT) {
  const api = usePlanApi();
  const { ready, data, error, refresh } = usePolledRead(...readOf(() => planReads(api).at(toValue(cut))));
  return { ready, plan: data, error, refresh };
}
