// The panel that reads a thread (the Home's threads): the session a conversation runs on, shown beside the page it was chosen on, in reading. Held by the layout: `show` opens it
// on a session and its title, `close` lets go. Read while it is open only: the session, again and again, its trace while a run goes and when a run starts or ends, and the
// conversation drawn from both by this layer's own rule (`buildChat`). It writes nothing: replying is T6's.
/** `session`: the id of the session to read; `title`: what the panel is called. */
export function useSessionThread() {
  const api = useSessionsApi();
  const tongue = useTongue();
  const open = ref(false);
  const session = ref("");
  const title = ref("");
  const id = computed(() => (open.value ? session.value : ""));
  const detail = usePolledRead(() => `session-thread-${id.value}`, () => (id.value ? api.detail(id.value) : Promise.resolve(null)), { watch: [id], when: () => !!id.value });
  const live = computed(() => !!detail.data.value && isOngoing(detail.data.value.session.status));
  const traced = usePolledRead(() => `session-thread-trace-${id.value}`, () => (id.value ? api.trace(id.value) : Promise.resolve(null)), { watch: [id], when: () => !!id.value && live.value, outside: true });   // a run's stream: nothing says it moved
  const runs = computed(() => (detail.data.value ? detail.data.value.runs.map((r) => `${r.id}:${r.status}`).join(",") : null));   // null: not read yet
  watch(runs, (now, before) => { if (changed(before, now)) void traced.refresh(); });
  const { persona } = usePersona(() => detail.data.value?.session.owner ?? "");
  const who = useChatWho(() => detail.data.value?.messages);
  const chat = computed(() => (detail.data.value ? buildChat(detail.data.value, traced.data.value ?? null, persona.value, who.value, tongue.value) : null));
  const show = (thread: { session: string; title: string }) => { session.value = thread.session; title.value = thread.title; open.value = true; };
  const close = () => { open.value = false; };
  return { open, session, title, chat, persona, error: detail.error, show, close };
}
