import { test } from "node:test";
import assert from "node:assert/strict";
import { ref, watch } from "vue";
import { mountComposable, startEach, tick } from "../../../../test/composable.ts";
import { whenNear } from "../../../../app/utils/near.ts";
import { useBoardSpot } from "./useBoardSpot.ts";

startEach(import.meta.url);

const placed = (id: number, lot = "") => ({ card: { id, lot } });
const board = () => ({ columns: [{ groups: [{ cards: [placed(1, "1.0")] }], states: [{ cards: [placed(2, "0.9"), placed(3)] }] }], strays: [placed(4, "0.9")] });
type Lane = { lot: string; folded: boolean };
/** The page's lanes, stood in: `unfold` toggles, as `foldLane` does. */
async function open(lanes?: Lane[]) {
  const unfolded: string[] = [];
  const held = ref(lanes);
  const unfold = (lot: string) => { unfolded.push(lot); held.value = held.value!.map((l) => (l.lot === lot ? { ...l, folded: !l.folded } : l)); };
  const mounted = await mountComposable(() => useBoardSpot((c) => `/cards/${c.id}`, () => board() as never, () => held.value, unfold));
  return { ...mounted, unfolded };
}

test("640:C10 a card drawn on the page is shown; a filtered one, or one of another board, is not", async () => {
  const { result, unmount } = await open();
  assert.deepEqual([1, 2, 3, 4, 9].map(result.shown), [true, true, true, true, false]);
  assert.equal(result.to({ id: 9 }), "/cards/9");
  await unmount();
});

test("640:C9 in lanes, a card is shown when its lot has a lane, folded or not; a stray needs none", async () => {
  const { result, unmount } = await open([{ lot: "0.9", folded: true }]);
  assert.deepEqual([1, 2, 3, 4].map(result.shown), [false, true, false, true]);
  await unmount();
});

test("640:C9 spot unfolds the folded lane of the card, never folds an open one, and lights the card for 1800 ms", async () => {
  const { result, unmount, unfolded } = await open([{ lot: "0.9", folded: true }, { lot: "1.0", folded: false }]);
  await result.spot(2);
  assert.deepEqual([unfolded, result.lit.value], [["0.9"], 2]);
  await result.spot(2);
  await result.spot(1);
  assert.deepEqual([unfolded, result.lit.value], [["0.9"], 1]);
  await tick(1799);
  assert.equal(result.lit.value, 1);
  await tick(1);
  assert.equal(result.lit.value, 0);
  await unmount();
});

test("640: a second spot of the same card puts it out and lights it again, for a whole time", async () => {
  const { result, unmount } = await open();
  const seen: number[] = [];
  watch(result.lit, (id) => seen.push(id), { flush: "sync" });
  await result.spot(3);
  await tick(1000);
  await result.spot(3);
  await tick(1000);
  assert.deepEqual(seen, [3, 0, 3]);
  await unmount();
});

test("a « Suit 2 » draws every tile whole before it lights one: made live, then drawn, none grows while the page scrolls to it", async (t) => {
  const before = globalThis.IntersectionObserver;
  t.after(() => { globalThis.IntersectionObserver = before; });
  Object.assign(globalThis, { IntersectionObserver: class { observe() { /* none comes near */ } unobserve() { /* none did */ } disconnect() { /* nothing held */ } } });
  const { result, unmount } = await open();
  const el = document.createElement("article"), said: string[] = [];
  whenNear(el, () => { said.push(`live, ${result.lit.value}`); whenNear(el, () => said.push(`drawn, ${result.lit.value}`)); });
  await result.spot(2);
  assert.deepEqual([said, result.lit.value], [["live, 0", "drawn, 0"], 2]);
  await unmount();
});
