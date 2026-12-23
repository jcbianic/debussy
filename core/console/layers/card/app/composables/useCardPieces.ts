// The acts of the rail's index of pieces (PiecesRegion): it reads the card under the page's own key, asks or requires a piece, and keeps the refusal to write it under the piece.
import type { Schemas } from "~/utils/gateway.gen";

export function useCardPieces(card: () => string) {
  const api = useCardsApi();
  const { data, ready, refresh } = usePolledRead(() => `card-${card()}`, () => api.detail(card()), { watch: [card], fresh: true });
  const { catchUp } = useCardDecide(card, () => data.value, refresh);
  const acting = useAct();
  const type = ref("");
  /** What the act wrote is read, so the decision that follows is not refused for it (ADR 0102). */
  const demand = async (of: string, ask: Schemas["Ask"]) => {
    type.value = of;
    if (await acting.run(async () => { await api.demand(card(), ask); await refresh(); })) catchUp();
  };
  watch(card, () => { type.value = ""; });
  return {
    detail: data, ready,
    asking: computed(() => ({ type: type.value, busy: acting.busy.value, failure: acting.failure.value })),
    ask: (of: string) => demand(of, wishBody(of)),
    require: (of: string, step: string) => demand(of, requireBody(data.value?.demands ?? [], step, of)),
    dismiss: () => { type.value = ""; },
  };
}
