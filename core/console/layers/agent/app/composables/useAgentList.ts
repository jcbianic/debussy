// The agents the core and the instance declare, read once (the gateway reads files for it: nothing polls it).
export function useAgentList() {
  const api = useAssignmentsApi();
  const asyncData = useAsyncData("agent-list", () => api.agents());
  /** To await in `<script setup>` so that the first read is done on the server. */
  const ready = asyncData.then(() => undefined);
  const agents = computed(() => asyncData.data.value?.agents ?? []);
  return { ready, data: asyncData.data, agents, error: asyncData.error };
}
