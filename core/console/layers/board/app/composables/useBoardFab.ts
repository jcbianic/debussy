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
  watch(board, () => { form.value = { ...form.value, type: "" }; });
  const add = () => adding.run(async () => {
    const card = await api.addCard(board.value, form.value);
    const name = targets.value.find((b) => b.id === board.value)?.name ?? board.value;
    toast.add({ title: t("board.fab.added", { id: card.id, name }), description: card.title, actions: [{ label: t("board.fab.see"), to: cardPath(card) }] });
    open.value = false;
    form.value = emptyNewBoardCard();
  });
  return { targets, open, board, form, adding, add };
}
