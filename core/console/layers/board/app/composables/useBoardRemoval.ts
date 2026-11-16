// Deleting the open board from its rail: the confirmation (open or not, the name typed), what the deletion takes (read when it opens, never
// polled), and the deleting, after which the page leaves for the boards' list, which is read again (the sidebar shares it). A refusal (a
// post's board, a run that cannot be stopped) stays in `removing.failure`, the board and its page as they were.
export function useBoardRemoval(id: Ref<string>) {
  const api = useBoardsApi();
  const boards = useBoardList();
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
  /** The board deleted: the dialog closes, the page goes to the boards' list. */
  const remove = () => removing.run(async () => {
    await api.remove(id.value);
    open.value = false;
    await navigateTo(BOARD_LIST_PATH);
    await boards.refresh();
  });
  return { open, typed, removal, reading, removing, remove };
}
