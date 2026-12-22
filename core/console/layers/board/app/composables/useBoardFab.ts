export function useBoardFab() {
  const { boards } = useBoardList();
  const api = useBoardsApi();
  const route = useRoute();
  const { said } = useNotify();
  const { t } = useI18n();
  const targets = computed(() => boardsOpenToCards(boards.value));
  const open = ref(false);
  const board = ref("");
  const form = ref(emptyNewBoardCard());
  const adding = useAct();
  const shown = () => (route.path.startsWith("/boards/") ? String(route.params.id ?? "") : undefined);

  watch(open, (opened) => { if (opened) board.value = cardFabBoard(targets.value, shown()); });
  watch(board, () => { form.value = { ...form.value, type: "" }; });
  const add = () => adding.run(async () => {
    const card = await api.addCard(board.value, form.value);
    const name = targets.value.find((b) => b.id === board.value)?.name ?? board.value;
    said(t("board.fab.added", { id: card.id, name }), { why: card.title, action: { label: t("board.fab.see"), to: cardPath(card) } });
    open.value = false;
    form.value = emptyNewBoardCard();
  });
  return { targets, open, board, form, adding, add };
}
