// The rule is the brick's (nothing is started or told for a paused card, what is told meanwhile is kept); here only the gesture and its refusal's why (ADR 0059).
export function useCardPause(id: Ref<string>, refresh: () => Promise<unknown>) {
  const api = useCardsApi();
  const { busy, failure, run } = useAct();
  const pause = (reason = "") => run(async () => { await api.pause(id.value, reason.trim()); await refresh(); });
  const resume = () => run(async () => { await api.resume(id.value); await refresh(); });
  return { busy, failure, pause, resume };
}
