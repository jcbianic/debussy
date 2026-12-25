export function useAgentList() {
  const api = useAssignmentsApi();
  const asyncData = useRead(...readOf(agentReads(api).list()));
  /** To await in `<script setup>` so that the first read is done on the server. */
  const ready = asyncData.then(() => undefined);
  const agents = computed(() => asyncData.data.value?.agents ?? []);
  return { ready, data: asyncData.data, agents, error: asyncData.error };
}
