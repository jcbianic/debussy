// Talking to the boards' masters from any page: the layout calls it, so that each board's master has its card in the header, and its
// conversation opens in a panel from wherever the Director is. A card per board that is defined (most instances have one), from the
// list the sidebar reads too (same key: one read), which carries each board's master; the panel is one, on the board whose card was
// clicked; what is told goes through the board, which makes its master born on the first message.
export function useBoardTalk() {
  const api = useBoardsApi();
  const { boards, data, refresh: refreshBoards } = useBoardList();
  const masters = computed<BoardMasters>(() => data.value?.masters ?? {});
  const cards = computed(() => boards.value.map((board) => ({ board, master: masters.value[board.id] ?? null, label: boardMasterLabel(board, boards.value.length) })));

  /** The board whose master's panel is open ("": none). */
  const talking = ref("");
  const open = computed({ get: () => talking.value !== "", set: (v: boolean) => { if (!v) talking.value = ""; } });
  const board = computed(() => boards.value.find((b) => b.id === talking.value) ?? null);
  const master = computed(() => masters.value[talking.value] ?? null);
  const { chat, refresh: refreshMaster } = useBoardMaster(computed(() => master.value?.id ?? ""), open);

  const telling = useAct();
  const message = ref("");
  /** What is written, told to the master of the board whose panel is open; its refusal is in `telling.failure`. */
  const tell = () => telling.run(async () => {
    await api.tell(talking.value, message.value);
    message.value = "";
    await refreshBoards();   // its master, born by that first message, comes in the list
    await refreshMaster();
  });
  return { cards, talking, open, board, master, chat, message, telling, tell };
}
