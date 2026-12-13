// The plan, read again when the ledger moves (cheap: the ledger alone), at a cut (the plain one by default). The one place that knows how a read
// is keyed (`planReadKey`): the plain cut is `plan`, shared with the sidebar's badge and the page; any other cut has its own key.
export function usePlanRead(cut: MaybeRefOrGetter<PlanCut> = PLAN_PLAIN_CUT) {
  const api = usePlanApi();
  const { ready, data, error, refresh } = usePolledRead(() => planReadKey(toValue(cut)), () => api.read(toValue(cut)));
  return { ready, plan: data, error, refresh };
}
