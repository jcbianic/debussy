// A card's orchestrator relieved by the Director (ADR 0042, D5): the act through the gateway, then the card read again. The rule is the
// brick's (refused while the orchestrator or a delegation works, a new one of its agent's file as it is now); here only the gesture and the refusal's why.
export function useCardRelief(id: Ref<string>, refresh: () => Promise<unknown>) {
  const api = useCardsApi();
  const { busy, failure, run } = useAct();
  /** Returns true when the orchestrator is relieved; otherwise the domain's why is in `failure`. */
  const relieve = (reason: string) => run(async () => { await api.relieve(id.value, reason.trim()); await refresh(); });
  return { busy, failure, relieve };
}
