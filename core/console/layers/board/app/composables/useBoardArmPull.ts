// Arming a card from a pull request (card 442), in the board's arming dialog: the pull requests of one of the board's pull groups (read
// when the dialog opens, from the module Git's minute of memory; anew on « Relire »; never polled), a pull request read by its address
// (typed, or a row of the list: one path for both) with what arming it would meet, the type and the text added, and the act that arms it.
// The board's groups and types are the page's own read (the same key: no second request).
import { boardPullEntries, boardPullTypeChosen, type BoardPull, type BoardPulls } from "../utils/boardArmPull.ts";

export function useBoardArmPull(board: MaybeRefOrGetter<string>, open: MaybeRefOrGetter<boolean>, armed: () => void) {
  const api = useBoardsApi();
  const detail = usePolledRead(() => `board-${toValue(board)}`, () => api.detail(toValue(board)), { watch: [() => toValue(board)] });
  const groups = computed(() => detail.data.value?.board.pulls ?? []);
  const types = computed(() => detail.data.value?.board.types ?? []);
  const states = computed(() => detail.data.value?.board.states ?? []);
  /** The group read ("" the board's first). */
  const group = ref("");
  const list = ref<BoardPulls | null>(null);
  const reading = useAct();
  const address = ref("");
  const preview = ref<BoardPull | null>(null);
  const previewing = useAct();
  const type = ref("");
  const brief = ref("");
  /** The state the card is born at: the type's birth, until chosen otherwise ("" when the core names no birth). */
  const state = ref("");
  const entries = computed(() => boardPullEntries(types.value.find((x) => x.id === type.value) ?? {}));
  /** The one place the state goes back to the birth of the type chosen (a type chosen, by hand or by `look`). */
  const rebirth = () => { state.value = entries.value.length ? (types.value.find((x) => x.id === type.value)?.birth ?? "") : ""; };
  watch(type, rebirth);
  const arming = useAct();

  /** The group's pull requests: from the minute of memory, or read anew on GitHub when `fresh`. A read for a group left since is dropped. */
  const read = (fresh = false) => reading.run(async () => {
    if (!groups.value.length) return;
    const asked = group.value;
    const found = await api.pulls(toValue(board), asked, fresh);
    if (asked === group.value) list.value = found;
  });
  // at once too: the region is drawn inside the open dialog, with the board already read by the page, so nothing changes after it is mounted
  watch(() => toValue(open), (opened) => { if (opened) void read(); }, { immediate: true });
  watch(group, () => { list.value = null; if (toValue(open)) void read(); });
  watch(groups, (now, before) => { if (!before.length && now.length && toValue(open)) void read(); });

  /** A pull request read by its address: what it says, and the refusal arming it would meet; the type offered first is the last one armed from a pull request. */
  let looked = 0;
  const look = (found: string) => previewing.run(async () => {
    const mine = ++looked;
    preview.value = null;
    const pull = await api.pull(toValue(board), found);
    if (mine !== looked) return;   // another was asked since: its answer is the one that counts
    preview.value = pull;
    type.value = boardPullTypeChosen(types.value, pull.last_type);
    rebirth();
  });
  /** A row of the list: its address is read, as a typed one is. */
  const choose = (number: number) => {
    const row = list.value?.pulls.find((p) => p.number === number);
    if (!row) return;
    address.value = "";
    void look(row.ref);
  };
  /** The pull request read, armed into a card: the dialog is told, the form empties. A refusal stays in the tab (`arming.failure`) and no card is made. */
  const arm = () => arming.run(async () => {
    if (!preview.value || preview.value.refusal) return;
    await api.armPull(toValue(board), preview.value.ref, type.value, brief.value, state.value);
    preview.value = null; address.value = ""; brief.value = "";
    armed();
  });
  return { groups, types, states, group, list, reading, address, preview, previewing, type, brief, state, entries, arming, read, look, choose, arm };
}
