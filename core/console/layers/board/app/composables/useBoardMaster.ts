// The board's master as its panel draws it: whether the panel is open, its read and its trace, through the Session brick's routes, and
// the conversation built from both by the Session layer's own rule (`buildChat`). Read while the panel is open only: its read again
// and again, its trace while a run goes and when a run starts or ends.
/** `id`: the master's session id ("": none yet). */
export function useBoardMaster(id: Ref<string>) {
  const api = useBoardsApi();
  const open = ref(false);
  const shown = computed(() => (open.value ? id.value : ""));
  const detail = usePolledRead(() => `board-master-${shown.value}`, () => (shown.value ? api.master(shown.value) : Promise.resolve(null)), {
    watch: [shown], when: () => !!shown.value,
  });
  const live = computed(() => !!detail.data.value && isOngoing(detail.data.value.session.status));
  const traced = usePolledRead(() => `board-master-trace-${shown.value}`, () => (shown.value ? api.masterTrace(shown.value) : Promise.resolve(null)), {
    watch: [shown], when: () => !!shown.value && live.value,
  });
  // A run that starts or ends changes what the trace says: it is read again then, even if nothing runs any more.
  const runs = computed(() => detail.data.value?.runs.map((r) => `${r.id}:${r.status}`).join(",") ?? "");
  watch(runs, (now, before) => { if (before && now !== before) void traced.refresh(); });

  const chat = computed(() => (detail.data.value ? buildChat(detail.data.value, traced.data.value ?? null) : null));
  /** Read again now: after a message told to it. */
  const refresh = () => detail.refresh();
  return { open, chat, refresh };
}
