// One agent, its assignments and its versions, read once per agent shown (the gateway reads its file for it: nothing polls it).
export function useAgent(id: Ref<string>) {
  const api = useAssignmentsApi();
  const asyncData = useAsyncData(() => `agent-${id.value}`, () => api.agent(id.value));
  /** To await in `<script setup>` so that the first read is done on the server. */
  const ready = asyncData.then(() => undefined);
  return { ready, data: asyncData.data, error: asyncData.error };
}
