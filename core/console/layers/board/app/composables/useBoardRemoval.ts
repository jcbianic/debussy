export function useBoardRemoval(own: Ref<string>) {
  const api = useBoardsApi();
  const boards = useBoardList();
  const asked = ref("");
  const id = computed(() => asked.value || own.value);
  const open = ref(false);
  const typed = ref("");
  const removal = ref<BoardRemoval | null>(null);
  const reading = useAct();
  const removing = useAct();
  const lead = useLead();
  watch(open, (opened) => {
    if (!opened) return;
    typed.value = "";
    removal.value = null;
    removing.failure.value = "";
    const asked = id.value;
    void reading.run(async () => { const found = await api.removal(asked); if (asked === id.value) removal.value = found; });
  });
  const ask = (board: string) => { asked.value = board; open.value = true; };
  const remove = () => removing.run(async () => {
    const go = lead(), resume = pausePolling();
    try {
      await api.remove(id.value);
      open.value = false;
      await go(BOARD_LIST_PATH);
    } finally { resume(); }
    await boards.refresh();
  });
  return { id, ask, open, typed, removal, reading, removing, remove };
}
