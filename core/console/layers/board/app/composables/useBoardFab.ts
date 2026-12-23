import type { BoardDetail } from "../utils/boards";

export function useBoardFab() {
  const { boards } = useBoardList();
  const api = useBoardsApi();
  const route = useRoute();
  const { said } = useNotify();
  const tongue = useTongue();
  const { t } = useI18n();
  const targets = computed(() => boardsOpenToCards(boards.value));
  const open = ref(false);
  const board = ref("");
  const form = ref(emptyNewBoardCard());
  const adding = useAct();
  const shown = () => (route.path.startsWith("/boards/") ? String(route.params.id ?? "") : undefined);

  watch(open, (opened) => { if (opened) board.value = cardFabBoard(targets.value, shown()); });
  // The list only names a board's types: what they ask and take is read with the board, while the form is open on it. Under a key of its own: every reader of a key reads
  // it again by the fetch of its first, and this one follows the form, so the page of the board would be drawn another's. A form that closes keeps what it was drawn from.
  // Until that read answers it is drawn from what the board's page holds, or it would grow under the eyes of who opened it there.
  const asked = ref("");
  const { data, error, refresh } = usePolledRead(() => `board-new-card-${asked.value}`, () => (asked.value ? api.detail(asked.value) : Promise.resolve(null)), { when: () => open.value && !!asked.value });
  watch([open, board], () => {
    if (!open.value) return;
    if (asked.value === board.value) void refresh();   // open again on the same board
    else asked.value = board.value;
  });
  const held = useNuxtApp().payload.data;
  const read = computed(() => [data.value, held[`board-${asked.value}`] as BoardDetail | undefined].find((d) => d?.board.id === asked.value)?.board ?? null);
  /** Why the board chosen could not be read: the form says it, and takes the card without what the board's types ask. */
  const unread = computed(() => (read.value || !error.value ? "" : errorText(error.value, tongue.value)));
  watch(board, () => { form.value = { ...form.value, type: "" }; });
  const add = () => adding.run(async () => {
    const card = await api.addCard(board.value, form.value);
    const name = targets.value.find((b) => b.id === board.value)?.name ?? board.value;
    said(t("board.fab.added", { id: card.id, name }), { why: card.title, action: { label: t("board.fab.see"), to: cardPath(card) } });
    open.value = false;
    form.value = emptyNewBoardCard();
  });
  return { targets, open, board, read, unread, form, adding, add };
}
