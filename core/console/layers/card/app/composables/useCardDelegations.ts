// The delegations of a card that the block at the end of its conversation draws (card 453), read under their own key (`card-delegations-<n>`, one read whatever their number; every 2 s while one works, none at rest): when
// the card, read under `card-<n>` as the page reads it, says an agent began or stopped working on it (`at_work`) or its handler changed run, they are read again. A delegate that starts after the
// handler's run ended appears without a reload, and the block goes when the handler takes the hand back.
import type { Delegation } from "../utils/cardDelegations";

export function useCardDelegations(card: () => string) {
  const api = useCardsApi();
  const { data: detail } = usePolledRead(() => `card-${card()}`, () => api.detail(card()), { watch: [card], fresh: true });
  const moved = computed(() => {
    const d = detail.value;
    return d ? JSON.stringify([d.handler ? [d.handler.id, d.handler.status, d.handler.runs] : null, d.activity.at_work.map((a) => a.session)]) : "";
  });
  // A delegation at work has its last step read from its stream, which nothing says moved: every 2 s while one works, never at rest.
  const read = usePolledRead(() => `card-delegations-${card()}`, () => api.delegations(card()), {
    watch: [card], ms: 2000, outside: true, when: (r) => !!r?.delegations.some((d) => d.state === "running"),
  });
  watch(moved, (now, before) => { if (before && now !== before) void read.refresh(); });
  return { delegations: computed<Delegation[]>(() => read.data.value?.delegations ?? []) };
}
