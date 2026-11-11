// One agent, its assignments, its versions and its learnings, read once per agent shown (the gateway reads its file for it: nothing
// polls it), and again when the page asks (`refresh`: a learning launched).
export function useAgent(id: Ref<string>) {
  const api = useAssignmentsApi();
  const asyncData = useAsyncData(() => `agent-${id.value}`, () => api.agent(id.value));
  /** To await in `<script setup>` so that the first read is done on the server. */
  const ready = asyncData.then(() => undefined);
  return { ready, data: asyncData.data, error: asyncData.error, refresh: () => asyncData.refresh() };
}
