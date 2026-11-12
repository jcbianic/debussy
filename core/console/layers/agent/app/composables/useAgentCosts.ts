// What a session of an agent costs, read on demand: when its tab is shown and when its window changes, never on a tick; the tab hidden
// reads nothing, and an answer that says the same leaves the data as it is (keepSame), so the charts are not drawn again.
import { toCostsQuery, type AgentCosts, type CostWindow } from "../utils/assignments";

export function useAgentCosts(id: Ref<string>, window: Ref<CostWindow>, shown: Ref<boolean>) {
  const api = useAssignmentsApi();
  const held: { data?: Ref<AgentCosts | null | undefined> } = {};
  const asyncData = useAsyncData(
    () => `agent-costs-${id.value}-${window.value}`,
    async () => (shown.value ? keepSame(held.data?.value, await api.costs(id.value, toCostsQuery(window.value))) : (held.data?.value ?? null)),
    { watch: [shown], lazy: true, server: false },
  );
  held.data = asyncData.data as Ref<AgentCosts | null | undefined>;
  return { data: asyncData.data, error: asyncData.error };
}
