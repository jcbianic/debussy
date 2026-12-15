// Read under its own key (`card-delegations-<n>`): one read whatever the number of delegations, every 2 s while one works, none at rest. A delegate that starts after the handler's run ended appears without a reload.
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
