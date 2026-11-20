// The names of the boards, by id: where the conversations of an agent are held (`agentPlace`). The agent's page reads them once, beside the agent:
// the Agent brick knows no board, it says the owner. A read that fails leaves the ids to say the places.
export function useAgentPlaces(): ComputedRef<Record<string, string>> {
  const api = useAssignmentsApi();
  const { data } = useAsyncData("agent-places", () => api.boards().catch(() => null));
  return computed(() => Object.fromEntries((data.value?.boards ?? []).map((b) => [b.id, b.name])));
}
