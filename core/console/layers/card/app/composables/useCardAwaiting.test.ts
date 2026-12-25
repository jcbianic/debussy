import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, settle, startEach } from "../../../../test/composable.ts";
import { detail } from "../../test/fixtures.ts";
import { useCardAwaiting } from "./useCardAwaiting.ts";

startEach(import.meta.url);

const waits = (id: number, board: string, word = "awaits") => ({ card: { id, board, title: `carte ${id}` }, word, since: "2026-11-11T10:00:00Z", late: false, why: "" });
const tally = (board: string, total: number) => ({ board, total, asks: 0, awaits: total, failed: 0, verdict: 0 });
/** What the card 9 asks: itself, on its board, and what awaits there. */
const serve = (cards: ReturnType<typeof waits>[], boards: Record<string, ReturnType<typeof tally>>) => {
  gateway.on("GET /api/cards/9", detail({ card: { ...detail().card, id: 9, board: "debussy" } }));
  gateway.on("GET /api/cards/awaiting", { cards, boards });
};

test("the count is the brick's for the open card's board, the open card among it; the next card is the first other one, that board's list alone being read", async () => {
  serve([waits(9, "debussy"), waits(2, "debussy"), waits(3, "debussy")], { debussy: tally("debussy", 3) });
  const { result, unmount } = await mountComposable(() => useCardAwaiting(ref("9")));
  await settle();
  assert.equal(result.count.value, 3, "the board's figure, the sidebar's");
  assert.equal(result.next.value?.card.id, 2);
  assert.deepEqual(gateway.to("GET /api/cards/awaiting").map((c) => c.query), [{ board: "debussy" }]);
  await unmount();
});

test("the next card is the first the brick lists: the cards that ask come before those that await", async () => {
  serve([waits(4, "debussy", "asks"), waits(2, "debussy")], { debussy: tally("debussy", 2) });
  const { result, unmount } = await mountComposable(() => useCardAwaiting(ref("9")));
  await settle();
  assert.equal(result.next.value?.card.id, 4);
  await unmount();
});

test("when nothing awaits on the board, there is no count and no next one", async () => {
  serve([], {});
  const { result, unmount } = await mountComposable(() => useCardAwaiting(ref("9")));
  await settle();
  assert.equal(result.count.value, 0);
  assert.equal(result.next.value, undefined);
  await unmount();
});

test("when the open card alone waits, it is counted and there is no next one", async () => {
  serve([waits(9, "debussy")], { debussy: tally("debussy", 1) });
  const { result, unmount } = await mountComposable(() => useCardAwaiting(ref("9")));
  await settle();
  assert.equal(result.count.value, 1);
  assert.equal(result.next.value, undefined);
  await unmount();
});

test("497:C7 after a verdict the first card that waits in the column goes before one of the board that waited longer", async () => {
  serve([waits(2, "debussy"), waits(5, "debussy"), waits(9, "debussy")], { debussy: tally("debussy", 3) });
  const { result, unmount } = await mountComposable(() => useCardAwaiting(ref("9")));
  await settle();
  assert.equal(result.after([7, 9, 5])?.card.id, 5);
  assert.equal(result.next.value?.card.id, 2, "the pill still leads to the whole board");
  await unmount();
});

test("497:C7 in the column the brick's order holds: the cards that ask before those that await", async () => {
  serve([waits(4, "debussy", "asks"), waits(2, "debussy")], { debussy: tally("debussy", 2) });
  const { result, unmount } = await mountComposable(() => useCardAwaiting(ref("9")));
  await settle();
  assert.equal(result.after([2, 4])?.card.id, 4);
  await unmount();
});

test("497:C7 never the open card, and a column with none that waits leads to the board's first", async () => {
  serve([waits(9, "debussy"), waits(2, "debussy")], { debussy: tally("debussy", 2) });
  const { result, unmount } = await mountComposable(() => useCardAwaiting(ref("9")));
  await settle();
  assert.equal(result.after([9, 7])?.card.id, 2);
  assert.equal(result.after([])?.card.id, 2);
  await unmount();
});
