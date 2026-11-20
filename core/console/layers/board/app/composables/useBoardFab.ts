// The floating button's state, held by the layout: whether its dialog is open, the board chosen (a tab each, those that can take a card; the
// board shown when there is one), the form, and the act that puts the card there. The boards come from the list the sidebar already reads.
export function useBoardFab() {
  const { boards } = useBoardList();
  const api = useBoardsApi();
  const route = useRoute();
  const toast = useToast();
  const { t } = useI18n();
  const targets = computed(() => boardsOpenToCards(boards.value));
  const open = ref(false);
  const board = ref("");
  const form = ref(emptyNewBoardCard());
  const adding = useAct();
  const shown = () => (route.path.startsWith("/boards/") ? String(route.params.id ?? "") : undefined);

  watch(open, (opened) => { if (opened) board.value = cardFabBoard(targets.value, shown()); });
  watch(board, () => { form.value = { ...form.value, type: "" }; });   // the types are the board's
  /** The form's card put on the chosen board: the dialog closes, the form empties, a toast leads to the card. */
  const add = () => adding.run(async () => {
    const card = await api.addCard(board.value, form.value);
    const name = targets.value.find((b) => b.id === board.value)?.name ?? board.value;
    toast.add({ title: t("board.fab.added", { id: card.id, name }), description: card.title, actions: [{ label: t("board.fab.see"), to: boardCardPath(board.value, card.id) }] });
    open.value = false;
    form.value = emptyNewBoardCard();
  });
  return { targets, open, board, form, adding, add };
}
