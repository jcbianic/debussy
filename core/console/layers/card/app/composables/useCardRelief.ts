// A card's handler set going again: asked to go on, or replaced. The rules are the brick's (a relief is refused while the handler or a delegation
// works); here only the gestures, a refusal's why (ADR 0042, D5), and why a card asked to go on is held back. The card is read under the page's own key.
export function useCardRelief(id: () => string) {
  const api = useCardsApi();
  const { refresh } = usePolledRead(() => `card-${id()}`, () => api.detail(id()), { watch: [id], fresh: true });
  const relieving = useAct();
  const relieve = (reason: string) => relieving.run(async () => { await api.relieve(id(), reason.trim()); await refresh(); });
  const relaunching = useAct();
  const held = ref("");
  const relaunch = () => relaunching.run(async () => { held.value = (await api.relaunch(id())).why; await refresh(); });
  watch(id, () => { held.value = ""; });
  return { relieving, relieve, relaunching, relaunch, held };
}
