// Une session ouverte : sa lecture (légère, relue en continu), sa trace (ce que ses runs ont fait : relue tant qu'un run tourne, et quand
// un run commence ou finit), la conversation qu'on tire des deux, son brouillon de message et ses actes (envoyer, arrêter, archiver,
// retitrer). La page de détail ne parle à la passerelle que par ici.
export function useSession(key: Ref<string>) {
  const api = useSessionsApi();
  const asyncData = useAsyncData(() => `session-${key.value}`, () => api.detail(key.value), { watch: [key] });
  const { data, refresh, error } = asyncData;
  usePolling(refresh);

  const now = useNow();
  const draft = ref("");
  const { busy, failure, run } = useAct();
  const live = computed(() => !!data.value && isOngoing(data.value.session.status));

  const traced = useAsyncData(() => `session-trace-${key.value}`, () => api.trace(key.value), { watch: [key] });
  const trace = computed(() => traced.data.value ?? null);
  usePolling(() => (live.value ? traced.refresh() : Promise.resolve()));
  // Un run qui commence ou finit change ce que la trace dit : on la relit alors, même si plus rien ne tourne.
  const runs = computed(() => data.value?.runs.map((r) => `${r.id}:${r.status}`).join(",") ?? "");
  watch(runs, (now, before) => { if (before && now !== before) void traced.refresh(); });

  const chat = computed(() => (data.value ? buildChat(data.value, trace.value) : null));

  const send = () => run(async () => { await api.tell(key.value, draft.value); draft.value = ""; await refresh(); });
  const stop = () => run(async () => { await api.stop(key.value, "arrêtée depuis la console"); await refresh(); });
  const archive = () => run(async () => { await api.archive(key.value, "archivée depuis la console"); await navigateTo("/sessions"); });

  /** Rend true quand le titre est changé (la page relit alors l'arbre, qui le montre aussi). */
  const annotate = (title: string) => run(async () => { await api.annotate(key.value, title); await refresh(); });

  /** À attendre dans `<script setup>` pour que la première lecture soit faite côté serveur. */
  const ready = Promise.all([asyncData, traced]).then(() => undefined);

  return { ready, data, trace, error, refresh, now, draft, failure, busy, live, chat, send, stop, archive, annotate };
}
