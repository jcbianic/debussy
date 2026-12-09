// « À armer pour vous »: the intakes of the plan's frontier addressed to the Director who reads, as the brick says them (`PlanView.yours`).
// The plan's own read, shared with the sidebar and the page (same key): nothing is filtered here.
export function usePlanForYou() {
  const { ready, plan, refresh } = usePlanRead();
  const rows = computed(() => planForYou(plan.value));
  return { ready, rows, refresh };
}
