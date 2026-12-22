import { boardPullEntries, boardPullTypeChosen, type BoardPull, type BoardPulls } from "../utils/boardArmPull.ts";

export function useBoardArmPull(board: MaybeRefOrGetter<string>, open: MaybeRefOrGetter<boolean>, armed: () => void) {
  const api = useBoardsApi();
  const detail = usePolledRead(() => `board-${toValue(board)}`, () => api.detail(toValue(board)), { watch: [() => toValue(board)] });
  const groups = computed(() => detail.data.value?.board.pulls ?? []);
  const types = computed(() => detail.data.value?.board.types ?? []);
  const states = computed(() => detail.data.value?.board.states ?? []);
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
  const rebirth = () => { state.value = entries.value.length ? (types.value.find((x) => x.id === type.value)?.birth ?? "") : ""; };
  watch(type, rebirth);
  const arming = useAct();

  const read = (fresh = false) => reading.run(async () => {
    if (!groups.value.length) return;
    const asked = group.value;
    const found = await api.pulls(toValue(board), asked, fresh);
    if (asked === group.value) list.value = found;
  });
  watch(() => toValue(open), (opened) => { if (opened) void read(); }, { immediate: true });
  watch(group, () => { list.value = null; if (toValue(open)) void read(); });
  watch(groups, (now, before) => { if (!before.length && now.length && toValue(open)) void read(); });

  let looked = 0;
  const look = (found: string) => previewing.run(async () => {
    const mine = ++looked;
    preview.value = null;
    const pull = await api.pull(toValue(board), found);
    if (mine !== looked) return;
    preview.value = pull;
    type.value = boardPullTypeChosen(types.value, pull.last_type);
    rebirth();
  });
  const choose = (number: number) => {
    const row = list.value?.pulls.find((p) => p.number === number);
    if (!row) return;
    address.value = "";
    void look(row.ref);
  };
  const arm = () => arming.run(async () => {
    if (!preview.value || preview.value.refusal) return;
    await api.armPull(toValue(board), preview.value.ref, type.value, brief.value, state.value);
    preview.value = null; address.value = ""; brief.value = "";
    armed();
  });
  return { groups, types, states, group, list, reading, address, preview, previewing, type, brief, state, entries, arming, read, look, choose, arm };
}
