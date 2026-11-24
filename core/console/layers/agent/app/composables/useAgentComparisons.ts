// The comparison of the posts an agent holds, read on demand: when its tab is first shown, never on a tick (the posts' work is read, so
// the agent's page does not carry it). A tab read is not read again: leaving it and coming back shows what was read.
import type { AgentComparisons } from "../utils/assignments";

export function useAgentComparisons(id: Ref<string>, shown: Ref<boolean>) {
  const api = useAssignmentsApi();
  const held: { data?: Ref<AgentComparisons | null | undefined> } = {};
  const asyncData = useAsyncData(
    () => `agent-comparisons-${id.value}`,
    async () => held.data?.value ?? (shown.value ? await api.comparisons(id.value) : null),
    { watch: [shown], lazy: true, server: false },
  );
  held.data = asyncData.data as Ref<AgentComparisons | null | undefined>;
  return { data: asyncData.data, error: asyncData.error };
}
