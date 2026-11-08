// Une session ouverte : sa lecture (relue en continu), son brouillon de message et ses trois actes (envoyer, arrêter, archiver).
// La page de détail ne parle à la passerelle que par ici.
export function useSession(key: Ref<string>) {
  const api = useSessionsApi();
  const asyncData = useAsyncData(() => `session-${key.value}`, () => api.detail(key.value), { watch: [key] });
  const { data, refresh, error } = asyncData;
  usePolling(refresh);

  const draft = ref("");
  const { busy, failure, run } = useAct();
  const live = computed(() => !!data.value && isOngoing(data.value.session.status));
  const thread = computed(() => (data.value ? buildThread(data.value) : []));

  const send = () => run(async () => { await api.tell(key.value, draft.value); draft.value = ""; await refresh(); });
  const stop = () => run(async () => { await api.stop(key.value, "arrêtée depuis la console"); await refresh(); });
  const archive = () => run(async () => { await api.archive(key.value, "archivée depuis la console"); await navigateTo("/sessions"); });

  /** À attendre dans `<script setup>` pour que la première lecture soit faite côté serveur. */
  const ready = asyncData.then(() => undefined);

  return { ready, data, error, refresh, draft, failure, busy, live, thread, send, stop, archive };
}
