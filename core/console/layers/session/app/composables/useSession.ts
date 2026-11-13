// An open session: its read (light, read again and again), its trace (what its runs did: read again while a run goes, and when a run
// starts or ends), the conversation drawn from both, its message draft and its acts (send, stop, archive, retitle). The detail page
// speaks to the gateway only through here.
export function useSession(key: Ref<string>) {
  const api = useSessionsApi();
  const detail = usePolledRead(() => `session-${key.value}`, () => api.detail(key.value), { watch: [key] });
  const { data, refresh, error } = detail;

  const now = useNow();
  const draft = ref("");
  const files = ref<File[]>([]);
  const sending = useAct();
  const stopping = useAct();
  const archiving = useAct();
  const annotating = useAct();
  const live = computed(() => !!data.value && isOngoing(data.value.session.status));

  const traced = usePolledRead(() => `session-trace-${key.value}`, () => api.trace(key.value), { watch: [key], when: () => live.value });
  const trace = computed(() => traced.data.value ?? null);
  // A run that starts or ends changes what the trace says: it is read again then, even if nothing runs any
  // more.
  const runs = computed(() => data.value?.runs.map((r) => `${r.id}:${r.status}`).join(",") ?? "");
  watch(runs, (now, before) => { if (before && now !== before) void traced.refresh(); });

  // Who speaks in it: the agent that owns it, read once (an owner that is no assignment has none).
  const { persona } = usePersona(() => data.value?.session.owner ?? "");
  // And who wrote to it: the Director, and the agent behind each session that did.
  const { director } = useDirectorSpeaker();
  const { agents } = useSessionSenders(() => [...new Set(data.value?.messages.map((m) => m.sender).filter(isSessionSender))].sort());
  const chat = computed(() => (data.value ? buildChat(data.value, trace.value, persona.value, { director: director.value, agents: agents.value }) : null));

  // One act, one state: each has its own busy and failure, shown by the presenter of that act.
  const send = () => sending.run(async () => {
    await api.tell(key.value, draft.value, await Promise.all(files.value.map(toUpload)));
    draft.value = ""; files.value = [];
    await refresh();
  });
  const stop = () => stopping.run(async () => { await api.stop(key.value, "arrêtée depuis la console"); await refresh(); });
  const archive = () => archiving.run(async () => { await api.archive(key.value, "archivée depuis la console"); await navigateTo("/observability/sessions"); });

  /** Returns true when the title is changed (the page then reads the tree again, which shows it too). */
  const annotate = (title: string) => annotating.run(async () => { await api.annotate(key.value, title); await refresh(); });

  /** To await in `<script setup>` so that the first read is done on the server. */
  const ready = Promise.all([detail.ready, traced.ready]).then(() => undefined);

  return { ready, data, trace, error, refresh, now, draft, files, live, chat, persona, sending, stopping, archiving, annotating, send, stop, archive, annotate };
}
