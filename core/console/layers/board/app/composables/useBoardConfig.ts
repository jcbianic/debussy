// A board's configuration: its read (read again and again, with the sessions it owns and its clone), the draft of its definition, and
// its acts (save the definition, speak to its master, designate the path of its clone, make it). The board's configuration page speaks to the gateway only through here.
export function useBoardConfig(id: Ref<string>) {
  const api = useBoardsApi();
  const detail = useAsyncData(() => `board-${id.value}`, () => api.detail(id.value), { watch: [id] });
  const { data, error, refresh } = detail;
  usePolling(refresh);

  // The definition's draft: taken from the file at the first read, kept while it is edited (reading again does not overwrite it).
  const draft = ref("");
  const dirty = computed(() => !!data.value && draft.value !== boardDraft(data.value));
  watch(data, (d, before) => { if (d && (!before || before.board.id !== d.board.id)) draft.value = boardDraft(d); }, { immediate: true });
  const reset = () => { if (data.value) draft.value = boardDraft(data.value); };

  const editing = useAct();
  const telling = useAct();
  const message = ref("");
  const cloning = useAct();
  const path = ref("");
  const designate = () => cloning.run(async () => { await api.designate(id.value, path.value.trim()); path.value = ""; await refresh(); });
  const clone = () => cloning.run(async () => { await api.clone(id.value); await refresh(); });
  const save = () => editing.run(async () => { await api.edit(id.value, draft.value); await refresh(); reset(); });
  const tell = () => telling.run(async () => { await api.tell(id.value, message.value); message.value = ""; await refresh(); });

  /** To await in `<script setup>` so that the first read is done on the server. */
  const ready = detail.then(() => undefined);
  return { ready, data, error, draft, dirty, reset, message, editing, telling, save, tell, path, cloning, designate, clone };
}
