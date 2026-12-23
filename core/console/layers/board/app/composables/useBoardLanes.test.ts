import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { mountComposable, nuxt, startEach } from "../../../../test/composable.ts";
import { useBoardLanes } from "./useBoardLanes.ts";

startEach(import.meta.url);

const placed = (id: number, lot: string, state = "todo") => ({ card: { id, lot, state } });
const column = (...cards: ReturnType<typeof placed>[]) => ({ id: "c", label: "c", count: cards.length, groups: [], drain: false, states: [{ state: "todo", label: "c", start: true, fold: false, grouped: 0, end: "", total: 0, lots: {}, cards }] });
const LOTS: { name: string; state: "open" | "landed" | "abandoned"; goal: string; cards: number }[] = [{ name: "1.0", state: "open", goal: "", cards: 1 }, { name: "0.9", state: "landed", goal: "", cards: 1 }];
const board = () => ({ columns: [column(placed(1, "1.0"), placed(2, "0.9"), placed(3, ""))], openByLot: { "0.9": 1 }, sought: false });
const open = (lots: typeof LOTS | null = LOTS, narrowed = false, id = "flux") => mountComposable(() => useBoardLanes(id, () => board() as never, () => lots ?? undefined, () => [], () => narrowed));

test("597:C7 the mode is kept per board, in `board-by-lot-<board>`, off by default", async () => {
  const { result, unmount } = await open();
  assert.equal(result.lanes.value, undefined);
  result.toggle();
  assert.equal(nuxt.states.get("cookie:board-by-lot-flux")!.value, true);
  assert.deepEqual(result.lanes.value!.map((l) => l.lot), ["1.0", "0.9", ""]);
  await unmount();
  const other = await open(LOTS, false, "autre");
  assert.equal(other.result.byLot.value, false);
  await other.unmount();
});

test("a landed lane is folded by default, and the Director's gesture wins; a narrowed page unfolds all by default", async () => {
  const { result, unmount } = await open(LOTS, false, "folds");
  result.toggle();
  assert.deepEqual(result.lanes.value!.map((l) => l.folded), [false, true, false]);
  result.foldLane("0.9");
  result.foldLane("1.0");
  assert.deepEqual(result.lanes.value!.map((l) => l.folded), [true, false, false]);
  await unmount();
  const narrow = await open(LOTS, true, "narrow");
  narrow.result.toggle();
  assert.deepEqual(narrow.result.lanes.value!.map((l) => l.folded), [false, false, false]);
  narrow.result.foldLane("1.0");   // the Director's gesture still wins under a filter, and stays when the filter goes
  assert.deepEqual(narrow.result.lanes.value!.map((l) => l.folded), [true, false, false]);
  await narrow.unmount();
});

test("a board that offers no lots has no mode, whatever was kept", async () => {
  const { result, unmount } = await open(null, false, "post");
  result.toggle();
  assert.equal(result.byLot.value, undefined);
  assert.equal(result.lanes.value, undefined);
  await unmount();
});

test("647:C7 the lane of an abandoned lot is folded by default", async () => {
  const { result, unmount } = await open([LOTS[0]!, { ...LOTS[1]!, state: "abandoned" }], false, "abandoned");
  result.toggle();
  assert.deepEqual(result.lanes.value!.map((l) => l.folded), [false, true, false]);
  await unmount();
});

/** A page whose landed lot is finished, whatever the test then changes: what it seeks, the lot's state. */
const finished = async (id: string) => {
  const [sought, state] = [ref(false), ref<"open" | "landed">("landed")];
  const drawn = () => ({ columns: [column(placed(1, "1.0"))].map((c) => ({ ...c, states: [...c.states, { ...c.states[0]!, state: "done", end: "done", lots: { "0.9": 1 }, cards: [] }] })), openByLot: {}, sought: sought.value });
  const mounted = await mountComposable(() => useBoardLanes(id, () => drawn() as never, () => [LOTS[0]!, { ...LOTS[1]!, state: state.value }], () => [], () => sought.value));
  mounted.result.toggle();
  const lane = () => mounted.result.lanes.value!.find((l) => l.lot === "0.9");
  return { ...mounted, sought, state, lane };
};

test("657:C3 a finished lot sought has its lane, unfolded; the filter gone, it has none", async () => {
  const { sought, lane, unmount } = await finished("sought");
  assert.equal(lane(), undefined);
  sought.value = true;
  assert.equal(lane()?.folded, false);
  sought.value = false;
  assert.equal(lane(), undefined);
  await unmount();
});

test("a lane folded by hand under a filter, gone and back, is still folded", async () => {
  const { result, sought, lane, unmount } = await finished("kept-fold");
  sought.value = true;
  result.foldLane("0.9");
  sought.value = false;
  assert.equal(lane(), undefined);
  sought.value = true;
  assert.equal(lane()?.folded, true);
  await unmount();
});

test("657:C6 a finished lot reopened has its lane again, and landed again has none", async () => {
  const { state, lane, unmount } = await finished("reopened");
  assert.equal(lane(), undefined);
  state.value = "open";
  assert.equal(lane()?.count, 1);
  state.value = "landed";
  assert.equal(lane(), undefined);
  await unmount();
});
