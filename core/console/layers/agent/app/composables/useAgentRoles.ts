// The roles the core and the instance declare, read once (the gateway reads files for it: nothing polls it).
export function useAgentRoles() {
  const api = useAssignmentsApi();
  const asyncData = useAsyncData("agent-roles", () => api.roles());
  /** To await in `<script setup>` so that the first read is done on the server. */
  const ready = asyncData.then(() => undefined);
  const roles = computed(() => asyncData.data.value?.roles ?? []);
  return { ready, data: asyncData.data, roles, error: asyncData.error };
}
