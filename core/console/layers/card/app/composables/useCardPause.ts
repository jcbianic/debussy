// A card put aside by the Director, or taken back (ADR 0059): the two acts through the gateway, then the card read again. The rule is the
// brick's (nothing is started or told for a paused card, what is told meanwhile is kept); here only the gesture and its refusal's why.
export function useCardPause(id: Ref<string>, refresh: () => Promise<unknown>) {
  const api = useCardsApi();
  const { busy, failure, run } = useAct();
  /** Returns true when the card is put aside (a reason is optional); otherwise the domain's why is in `failure`. */
  const pause = (reason = "") => run(async () => { await api.pause(id.value, reason.trim()); await refresh(); });
  /** Returns true when the card is back at work. */
  const resume = () => run(async () => { await api.resume(id.value); await refresh(); });
  return { busy, failure, pause, resume };
}
