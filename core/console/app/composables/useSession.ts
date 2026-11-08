// Une session ouverte : sa lecture (relue en continu), son brouillon de message et ses trois actes (envoyer, arrêter, fermer).
// Les pages et les composants Session ne parlent à la passerelle que par ici.
export function useSession(key: Ref<string>) {
  const api = useSessionsApi();
  const asyncData = useAsyncData(() => `session-${key.value}`, () => api.detail(key.value), { watch: [key] });
  const { data, refresh, error } = asyncData;
  usePolling(refresh);

  const draft = ref("");
  const failure = ref("");
  const busy = ref(false);
  const live = computed(() => !!data.value && isLive(data.value.session.status));
  const thread = computed(() => (data.value ? buildThread(data.value) : []));

  async function act(fn: () => Promise<unknown>) {
    busy.value = true; failure.value = "";
    try { await fn(); } catch (e) { failure.value = errorText(e); } finally { busy.value = false; }
  }
  const send = () => act(async () => { await api.tell(key.value, draft.value); draft.value = ""; await refresh(); });
  const stop = () => act(async () => { await api.stop(key.value); await refresh(); });
  const close = () => act(async () => { await api.stop(key.value, "fermée depuis la console"); await navigateTo("/"); });

  /** À attendre dans `<script setup>` pour que la première lecture soit faite côté serveur. */
  const ready = asyncData.then(() => undefined);

  return { ready, data, error, refresh, draft, failure, busy, live, thread, send, stop, close };
}
