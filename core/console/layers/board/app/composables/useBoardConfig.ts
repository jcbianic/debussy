// La configuration d'un board : sa lecture (relue en continu), le brouillon de sa définition, et ses actes (enregistrer la définition,
// parler à son master). Les sessions qui le configurent (son auteur, son master) viennent avec sa lecture. La page d'édition du board ne
// parle à la passerelle que par ici.
export function useBoardConfig(id: Ref<string>) {
  const api = useBoardsApi();
  const detail = useAsyncData(() => `board-${id.value}`, () => api.detail(id.value), { watch: [id] });
  const { data, error, refresh } = detail;
  usePolling(refresh);

  // Le brouillon de la définition : pris du fichier à la première lecture, gardé tant qu'on l'édite (la relecture ne l'écrase pas).
  const draft = ref("");
  const dirty = computed(() => !!data.value && draft.value !== boardDraft(data.value));
  watch(data, (d, before) => { if (d && (!before || before.board.id !== d.board.id)) draft.value = boardDraft(d); }, { immediate: true });
  const reset = () => { if (data.value) draft.value = boardDraft(data.value); };

  const editing = useAct();
  const telling = useAct();
  const message = ref("");

  const save = () => editing.run(async () => { await api.edit(id.value, draft.value); await refresh(); reset(); });
  const tell = () => telling.run(async () => { await api.tell(id.value, message.value); message.value = ""; await refresh(); });

  /** À attendre dans `<script setup>` pour que la première lecture soit faite côté serveur. */
  const ready = detail.then(() => undefined);
  return { ready, data, error, draft, dirty, reset, message, editing, telling, save, tell };
}
