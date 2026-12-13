import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, settle, startEach } from "../../../../test/composable.ts";
import { useCardAwaiting } from "./useCardAwaiting.ts";

startEach(import.meta.url);

const waits = (id: number, board: string, word = "awaits") => ({ card: { id, board, title: `carte ${id}` }, word, since: "2026-11-11T10:00:00Z", late: false, why: "" });
const tally = (board: string, total: number) => ({ board, total, asks: 0, awaits: total, failed: 0, verdict: 0 });

test("the count is the brick's for the open card's board, the open card among it; the next card is the first other one of that board, never another board's", async () => {
  gateway.on("GET /api/cards/awaiting", { cards: [waits(1, "autre"), waits(9, "debussy"), waits(2, "debussy"), waits(3, "debussy")], boards: { autre: tally("autre", 1), debussy: tally("debussy", 3) } });
  const { result, unmount } = await mountComposable(() => useCardAwaiting(ref("9"), () => "debussy"));
  await settle();
  assert.equal(result.count.value, 3, "the board's figure, the sidebar's");
  assert.equal(result.next.value?.card.id, 2);
  await unmount();
});

test("the next card is the first the brick lists: the cards that ask come before those that await", async () => {
  gateway.on("GET /api/cards/awaiting", { cards: [waits(4, "debussy", "asks"), waits(2, "debussy")], boards: { debussy: tally("debussy", 2) } });
  const { result, unmount } = await mountComposable(() => useCardAwaiting(ref("9"), () => "debussy"));
  await settle();
  assert.equal(result.next.value?.card.id, 4);
  await unmount();
});

test("when nothing awaits on the board, there is no count and no next one", async () => {
  gateway.on("GET /api/cards/awaiting", { cards: [waits(1, "autre")], boards: { autre: tally("autre", 1) } });
  const { result, unmount } = await mountComposable(() => useCardAwaiting(ref("9"), () => "debussy"));
  await settle();
  assert.equal(result.count.value, 0);
  assert.equal(result.next.value, undefined);
  await unmount();
});

test("when the open card alone waits, it is counted and there is no next one", async () => {
  gateway.on("GET /api/cards/awaiting", { cards: [waits(9, "debussy")], boards: { debussy: tally("debussy", 1) } });
  const { result, unmount } = await mountComposable(() => useCardAwaiting(ref("9"), () => "debussy"));
  await settle();
  assert.equal(result.count.value, 1);
  assert.equal(result.next.value, undefined);
  await unmount();
});

test("497:C7 after a verdict the first card that waits in the column goes before one of the board that waited longer", async () => {
  gateway.on("GET /api/cards/awaiting", { cards: [waits(2, "debussy"), waits(5, "debussy"), waits(9, "debussy")], boards: { debussy: tally("debussy", 3) } });
  const { result, unmount } = await mountComposable(() => useCardAwaiting(ref("9"), () => "debussy"));
  await settle();
  assert.equal(result.after([7, 9, 5])?.card.id, 5);
  assert.equal(result.next.value?.card.id, 2, "the pill still leads to the whole board");
  await unmount();
});

test("497:C7 in the column the brick's order holds: the cards that ask before those that await", async () => {
  gateway.on("GET /api/cards/awaiting", { cards: [waits(4, "debussy", "asks"), waits(2, "debussy")], boards: { debussy: tally("debussy", 2) } });
  const { result, unmount } = await mountComposable(() => useCardAwaiting(ref("9"), () => "debussy"));
  await settle();
  assert.equal(result.after([2, 4])?.card.id, 4);
  await unmount();
});

test("497:C7 never the open card, and a column with none that waits leads to the board's first", async () => {
  gateway.on("GET /api/cards/awaiting", { cards: [waits(9, "debussy"), waits(2, "debussy")], boards: { debussy: tally("debussy", 2) } });
  const { result, unmount } = await mountComposable(() => useCardAwaiting(ref("9"), () => "debussy"));
  await settle();
  assert.equal(result.after([9, 7])?.card.id, 2);
  assert.equal(result.after([])?.card.id, 2);
  await unmount();
});
