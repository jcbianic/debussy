export function usePlanForYou(cut: MaybeRefOrGetter<PlanCut> = PLAN_PLAIN_CUT) {
  const { ready, plan, refresh } = usePlanRead(cut);
  const rows = computed(() => planForYou(plan.value));
  return { ready, rows, refresh };
}
