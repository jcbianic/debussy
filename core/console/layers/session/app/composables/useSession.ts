// Une session ouverte : sa lecture (relue en continu), son brouillon de message et ses actes (envoyer, arrêter, fermer, retitrer).
// La page de détail ne parle à la passerelle que par ici.
export function useSession(key: Ref<string>) {
  const api = useSessionsApi();
  const asyncData = useAsyncData(() => `session-${key.value}`, () => api.detail(key.value), { watch: [key] });
  const { data, refresh, error } = asyncData;
  usePolling(refresh);

  const draft = ref("");
  const { busy, failure, run } = useAct();
  const live = computed(() => !!data.value && isLive(data.value.session.status));
  const thread = computed(() => (data.value ? buildThread(data.value) : []));

  const send = () => run(async () => { await api.tell(key.value, draft.value); draft.value = ""; await refresh(); });
  const stop = () => run(async () => { await api.stop(key.value); await refresh(); });
  /** Rend true quand le titre est changé (la page relit alors l'arbre, qui le montre aussi). */
  const annotate = (title: string) => run(async () => { await api.annotate(key.value, title); await refresh(); });
  const close = () => run(async () => { await api.stop(key.value, "fermée depuis la console"); await navigateTo("/sessions"); });

  /** À attendre dans `<script setup>` pour que la première lecture soit faite côté serveur. */
  const ready = asyncData.then(() => undefined);

  return { ready, data, error, refresh, draft, failure, busy, live, thread, send, stop, close, annotate };
}
