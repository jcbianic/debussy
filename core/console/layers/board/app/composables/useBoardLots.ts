// A board's lots (card 568, ADR 0123): read by the key its configuration page reads (`board-<id>`: one read), declared, landed, abandoned or removed, then read again.
// The page's region speaks to the gateway only through here.
import { emptyBoardLot, toBoardAbandonRequest, toBoardLandRequest, toBoardLotRequest, toBoardOpenRequest, type BoardLot } from "../utils/boardLots";

export function useBoardLots(id: MaybeRefOrGetter<string>) {
  const api = useBoardsApi();
  const reads = boardReads(api);
  const tongue = useTongue();
  const detail = usePolledRead(...readOf(() => reads.detail(toValue(id))), { watch: [() => toValue(id)] });
  /** `read`: whether the board was read, before which it is not said to have no such lot; `unread`: why it was not. */
  const read = computed(() => !!detail.data.value);
  const unread = computed(() => (detail.error.value && !read.value ? errorText(detail.error.value, tongue.value) : ""));
  const lots = computed<BoardLot[]>(() => detail.data.value?.board.lots ?? []);
  const meaning = computed(() => detail.data.value?.board.lots_meaning ?? "");
  const acting = useAct();
  const form = ref(emptyBoardLot());
  /** Why the steward of the lot just renamed was not told (card 665), with that lot's new name: it falls at the next gesture. */
  const untold = ref<{ lot: string; why: string }>();
  const act = (gesture: () => Promise<void>) => { untold.value = undefined; return acting.run(gesture); };
  const set = () => act(async () => { await api.lot(toValue(id), toBoardLotRequest(form.value)); form.value = emptyBoardLot(); await detail.refresh(); });
  const land = (name: string) => act(async () => { await api.lot(toValue(id), toBoardLandRequest(name)); await detail.refresh(); });
  const abandon = (name: string) => act(async () => { await api.lot(toValue(id), toBoardAbandonRequest(name)); await detail.refresh(); });
  /** A closed lot reopened (card 598). */
  const reopen = (name: string) => act(async () => { await api.lot(toValue(id), toBoardOpenRequest(name)); await detail.refresh(); });
  /** The goal of a lot changed, from its own page (card 598): true when it is, so the field can close. */
  const setGoal = (name: string, goal: string) => act(async () => { await api.lot(toValue(id), toBoardLotRequest({ name, goal })); await detail.refresh(); });
  const lead = useLead();
  /** A lot renamed from its own page (card 663): the board read again, then the address follows, in the same act (the region keeps the lot meanwhile). No poll goes
   *  until then: the gateway knows the former name no more, and the page still reads under it. */
  const rename = (name: string, to: string) => act(async () => {
    const go = lead(), resume = pausePolling();
    try {
      const { untold: why } = await api.renameLot(toValue(id), name, to);
      if (why) untold.value = { lot: to, why };
      await detail.refresh();
      await go(boardLotPath(toValue(id), to), { replace: true });
    } finally { resume(); }
  });
  const remove = (name: string) => act(async () => { await api.unlot(toValue(id), name); await detail.refresh(); });
  return { ready: detail.ready, read, unread, lots, meaning, form, acting, untold, set, land, abandon, reopen, setGoal, rename, remove };
}
