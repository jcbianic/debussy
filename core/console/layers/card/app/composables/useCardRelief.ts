// The rule is the brick's (refused while the handler or a delegation works); here only the gesture and the refusal's why (ADR 0042, D5).
export function useCardRelief(id: Ref<string>, refresh: () => Promise<unknown>) {
  const api = useCardsApi();
  const { busy, failure, run } = useAct();
  const relieve = (reason: string) => run(async () => { await api.relieve(id.value, reason.trim()); await refresh(); });
  return { busy, failure, relieve };
}
