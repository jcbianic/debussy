// A session's conversation, read once for every reader (ADR 0104 D1, D3): its detail (light, read again and again), its trace (what its runs did: read again while a run goes, and
// when a run starts or ends), and the chat drawn from both with the persona of the agent that owns it and the author of each message. The reads' keys are common (`session-<id>`,
// `session-trace-<id>`): two readers of one session share the data and the timer. An empty `id` is a session not yet born: nothing is read.
/** `first`: whether the first read that finds runs already over has the trace read again (the panels' way: under load a run may end between two reads); the session's own page keeps its way, `false`. */
export function useSessionConversation(id: MaybeRefOrGetter<string>, o: { first?: boolean } = {}) {
  const api = useSessionsApi();
  const tongue = useTongue();
  const key = computed(() => toValue(id));
  const detail = usePolledRead(() => `session-${key.value}`, () => (key.value ? api.detail(key.value) : Promise.resolve(null)), { watch: [key], when: () => !!key.value });
  const { data, refresh, error } = detail;
  const live = computed(() => !!data.value && isOngoing(data.value.session.status));
  const traced = usePolledRead(() => `session-trace-${key.value}`, () => (key.value ? api.trace(key.value) : Promise.resolve(null)), { watch: [key], when: () => !!key.value && live.value, outside: true });   // a run's stream: nothing says it moved
  const trace = computed(() => traced.data.value ?? null);
  // A run that starts or ends changes what the trace says: it is read again then, even if nothing runs any more, and when the first read finds runs already over (under load,
  // one may end between two reads: nothing is live then for the trace to follow).
  const runs = computed(() => (data.value ? data.value.runs.map((r) => `${r.id}:${r.status}`).join(",") : null));   // null: not read yet
  watch(runs, (now, before) => { if (o.first === false ? changed(before, now) : !!now && now !== before) void traced.refresh(); });

  // Who speaks in it: the agent that owns it, read once (an owner that is no assignment has none). And who wrote to it.
  const { persona } = usePersona(() => data.value?.session.owner ?? "");
  const who = useChatWho(() => data.value?.messages);
  const chat = computed(() => (data.value ? buildChat(data.value, trace.value, persona.value, who.value, tongue.value) : null));

  /** To await in `<script setup>` so that the first read is done on the server. */
  const ready = Promise.all([detail.ready, traced.ready]).then(() => undefined);
  return { ready, data, chat, persona, live, trace, error, refresh };
}
