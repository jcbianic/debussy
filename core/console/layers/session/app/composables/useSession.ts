// An open session: its read (light, read again and again), its trace (what its runs did: read again while a run goes, and when a run
// starts or ends), the conversation drawn from both, its message draft and its acts (send, stop, archive, retitle). The detail page
// speaks to the gateway only through here.
export function useSession(key: Ref<string>) {
  const api = useSessionsApi();
  const asyncData = useAsyncData(() => `session-${key.value}`, () => api.detail(key.value), { watch: [key] });
  const { data, refresh, error } = asyncData;
  usePolling(() => (isNotFound(error.value) ? Promise.resolve() : refresh()));   // what does not exist is not asked for again

  const now = useNow();
  const draft = ref("");
  const { busy, failure, run } = useAct();
  const live = computed(() => !!data.value && isOngoing(data.value.session.status));

  const traced = useAsyncData(() => `session-trace-${key.value}`, () => api.trace(key.value), { watch: [key] });
  const trace = computed(() => traced.data.value ?? null);
  usePolling(() => (live.value ? traced.refresh() : Promise.resolve()));
  // A run that starts or ends changes what the trace says: it is read again then, even if nothing runs any
  // more.
  const runs = computed(() => data.value?.runs.map((r) => `${r.id}:${r.status}`).join(",") ?? "");
  watch(runs, (now, before) => { if (before && now !== before) void traced.refresh(); });

  const chat = computed(() => (data.value ? buildChat(data.value, trace.value) : null));

  const send = () => run(async () => { await api.tell(key.value, draft.value); draft.value = ""; await refresh(); });
  const stop = () => run(async () => { await api.stop(key.value, "arrêtée depuis la console"); await refresh(); });
  const archive = () => run(async () => { await api.archive(key.value, "archivée depuis la console"); await navigateTo("/sessions"); });

  /** Returns true when the title is changed (the page then reads the tree again, which shows it too). */
  const annotate = (title: string) => run(async () => { await api.annotate(key.value, title); await refresh(); });

  /** To await in `<script setup>` so that the first read is done on the server. */
  const ready = Promise.all([asyncData, traced]).then(() => undefined);

  return { ready, data, trace, error, refresh, now, draft, failure, busy, live, chat, send, stop, archive, annotate };
}
