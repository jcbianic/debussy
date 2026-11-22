// The conversation of a session as a panel draws it, through the Session brick's routes: its read, again and again, its trace while a run
// goes and when a run starts or ends, and the chat built from both by the Session layer's own rule (`buildChat`). Read only while `id` is
// not empty. The recruits' panel and the stewards' panel are its two users; each gives its `prefix` so their reads keep their own keys.
/** `id`: the session shown ("": none, nothing is read); `prefix`: the key of the reads, `<prefix>-talk-<id>` and `<prefix>-trace-<id>`. */
export function useBoardSessionChat(id: Ref<string>, prefix: string) {
  const tongue = useTongue();
  const api = useBoardsApi();
  const read = usePolledRead(() => `${prefix}-talk-${id.value}`, () => (id.value ? api.steward(id.value) : Promise.resolve(null)), { watch: [id], when: () => !!id.value });
  const live = computed(() => !!read.data.value && isOngoing(read.data.value.session.status));
  const traced = usePolledRead(() => `${prefix}-trace-${id.value}`, () => (id.value ? api.stewardTrace(id.value) : Promise.resolve(null)), { watch: [id], when: () => !!id.value && live.value, outside: true });
  // A run that starts or ends changes what the trace says: it is read again then, even if nothing runs any more, and when the first read
  // finds the runs already over (under load, one may end between two reads: nothing is « live » then for the trace to follow).
  const runs = computed(() => read.data.value?.runs.map((r) => `${r.id}:${r.status}`).join(",") ?? "");
  watch(runs, (now, before) => { if (now && now !== before) void traced.refresh(); });
  const chat = computed(() => (read.data.value ? buildChat(read.data.value, traced.data.value ?? null, null, undefined, tongue.value) : null));
  return { read, chat };
}
