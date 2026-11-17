// Deleting a board, from its page or from the list of boards: the confirmation (open or not, the name typed), what the deletion takes (read when it opens, never
// polled), and the deleting, after which the page leaves for the boards' list, which is read again (the sidebar shares it). A refusal (a
// post's board, a run that cannot be stopped) stays in `removing.failure`, the board and its page as they were.
export function useBoardRemoval(own: Ref<string>) {
  const api = useBoardsApi();
  const boards = useBoardList();
  // The open board's, or, from a list, the one asked for (`ask`).
  const asked = ref("");
  const id = computed(() => asked.value || own.value);
  const open = ref(false);
  const typed = ref("");
  const removal = ref<BoardRemoval | null>(null);
  const reading = useAct();
  const removing = useAct();
  watch(open, (opened) => {
    if (!opened) return;
    typed.value = "";
    removal.value = null;
    removing.failure.value = "";
    const asked = id.value;
    void reading.run(async () => { const found = await api.removal(asked); if (asked === id.value) removal.value = found; });
  });
  /** The confirmation opened for the board `board` of a list. */
  const ask = (board: string) => { asked.value = board; open.value = true; };
  /** The board deleted: the dialog closes, the page goes to the boards' list. */
  const remove = () => removing.run(async () => {
    const resume = pausePolling();   // the page reads the board: once it is gone, no tick may read it again before the page has left
    try {
      await api.remove(id.value);
      open.value = false;
      await navigateTo(BOARD_LIST_PATH);
    } finally { resume(); }
    await boards.refresh();
  });
  return { id, ask, open, typed, removal, reading, removing, remove };
}
