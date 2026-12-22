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

  const { persona } = usePersona(() => data.value?.session.owner ?? "");
  const who = useChatWho(() => data.value?.messages);
  const chat = computed(() => (data.value ? buildChat(data.value, trace.value, persona.value, who.value, tongue.value) : null));

  /** To await in `<script setup>` so that the first read is done on the server. */
  const ready = Promise.all([detail.ready, traced.ready]).then(() => undefined);
  return { ready, data, chat, persona, live, trace, error, refresh };
}
