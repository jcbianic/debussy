// Une session ouverte : sa lecture (relue en continu) et la conversation qu'on en tire, son brouillon de message et ses trois actes
// (envoyer, arrêter, archiver).
// La page de détail ne parle à la passerelle que par ici.
export function useSession(key: Ref<string>) {
  const api = useSessionsApi();
  const asyncData = useAsyncData(() => `session-${key.value}`, () => api.detail(key.value), { watch: [key] });
  const { data, refresh, error } = asyncData;
  usePolling(refresh);

  const now = useNow();
  const draft = ref("");
  const { busy, failure, run } = useAct();
  const live = computed(() => !!data.value && isOngoing(data.value.session.status));
  const chat = computed(() => (data.value ? buildChat(data.value) : null));

  const send = () => run(async () => { await api.tell(key.value, draft.value); draft.value = ""; await refresh(); });
  const stop = () => run(async () => { await api.stop(key.value, "arrêtée depuis la console"); await refresh(); });
  const archive = () => run(async () => { await api.archive(key.value, "archivée depuis la console"); await navigateTo("/sessions"); });

  /** À attendre dans `<script setup>` pour que la première lecture soit faite côté serveur. */
  const ready = asyncData.then(() => undefined);

  return { ready, data, error, refresh, now, draft, failure, busy, live, chat, send, stop, archive };
}
