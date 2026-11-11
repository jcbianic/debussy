// The cards of an open lane: their read (in the columns of its board, light, read again and again), what the dialog offers (the board's
// cards it does not hold, read when it opens), and the acts of the Director on them (make some join, with or without taking them out
// of another lane; make one leave; move one among the states of its board; relaunch its orchestrator; fold the tiles). The lane's own
// read is the page's (useLane): `refreshLane` reads it again once the cards changed.
import type { LaneCard } from "../utils/lanes";

export function useLaneCards(id: Ref<string>, board: Ref<string>, refreshLane: () => Promise<unknown>) {
  const api = useLanesApi();
  const read = usePolledRead(() => `lane-cards-${id.value}`, () => api.cards(id.value), { watch: [id] });
  const columns = computed(() => read.data.value?.columns ?? []);
  const strays = computed(() => read.data.value?.strays ?? []);
  const held = computed(() => laneHeld(read.data.value ?? null));
  const refresh = () => Promise.all([read.refresh(), refreshLane()]);

  const open = ref(false);
  const chosen = ref<number[]>([]);
  const takeOut = ref(false);
  const offered = ref<LaneCard[]>([]);
  const offeredTotal = ref(0);
  const reading = useAct();
  const joining = useAct();
  const leaving = useAct();
  const moving = useAct();
  const relaunching = useAct();
  const told = ref<string[]>([]);
  const candidates = computed(() => laneCandidates(offered.value, held.value.map((c) => c.id)));
  /** How many of the board's cards the dialog does not offer, the list being capped: the oldest ones. */
  const unoffered = computed(() => Math.max(0, offeredTotal.value - offered.value.length));
  const folds = ref<Record<number, boolean>>({});

  watch(open, (opened) => { if (opened) void reading.run(async () => { const listing = await api.candidates(board.value); offered.value = listing.cards; offeredTotal.value = listing.total; }); });

  /** The chosen cards join, taken out of their other lane when `move`: the dialog closes and the form empties; what could not be told is kept in `notTold`. Returns true when they joined; otherwise the brick's refusal is in `joining.failure`. */
  const join = () => joining.run(async () => {
    const done = await api.join(id.value, chosen.value, takeOut.value);
    told.value = laneNotTold(done);
    open.value = false; chosen.value = []; takeOut.value = false;
    await refresh();
  });
  /** A card leaves the lane. */
  const leave = (card: number) => leaving.run(async () => { told.value = laneNotTold(await api.leave(id.value, [card])); await refresh(); });
  /** A card moved to a state of its board; its refusal is in `moving.failure`. */
  const moveCard = (card: number, to: string) => moving.run(async () => { await api.moveCard(card, to); await read.refresh(); });
  /** A card's orchestrator asked where it is; a refusal (the pause) is in `relaunching.failure`. */
  const relaunch = (card: number) => relaunching.run(async () => { await api.relaunchCard(card); await read.refresh(); });
  /** One tile reduced to a line, or opened again, for as long as the page is open. */
  const fold = (card: number, to: boolean) => { folds.value = { ...folds.value, [card]: to }; };

  return {
    ready: read.ready, columns, strays, held, open, chosen, takeOut, candidates, unoffered, reading, joining, join, leaving, leave, moving, moveCard, relaunching, relaunch,
    notTold: computed(() => told.value), folds, fold,
  };
}
