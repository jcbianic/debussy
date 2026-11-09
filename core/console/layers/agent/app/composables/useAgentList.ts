// The agents not archived, newest first (200 at most for now), read again and again.
export function useAgentList() {
  const api = useAgentsApi();
  const asyncData = useAsyncData("agents", () => api.list({ limit: 200 }));
  const { data, error, refresh } = asyncData;
  usePolling(refresh, { key: "agents" });
  const agents = computed(() => data.value?.agents ?? []);
  const total = computed(() => data.value?.total ?? 0);
  /** To await in `<script setup>` so that the first read is done on the server. */
  const ready = asyncData.then(() => undefined);
  return { ready, data, agents, total, error, refresh };
}
