import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, settle, startEach } from "../../../../test/composable.ts";
import { useCardAwaiting } from "./useCardAwaiting.ts";

startEach(import.meta.url);

const waits = (id: number, board: string, word = "awaits") => ({ card: { id, board, title: `carte ${id}` }, word, since: "2026-11-11T10:00:00Z", late: false });

test("the other cards, and the next one, are those of the open card's board, the longest wait first: the next card is the one that has waited longest on the open card's board, never another board's", async () => {
  gateway.on("GET /api/cards/awaiting", { cards: [waits(1, "autre"), waits(2, "debussy"), waits(3, "debussy"), waits(9, "debussy")] });
  const { result, unmount } = await mountComposable(() => useCardAwaiting(ref("9"), () => "debussy"));
  await settle();
  assert.equal(result.next.value?.card.id, 2);
  assert.deepEqual(result.others.value.map((a) => a.card.id), [2, 3], "the header counts the open card's board alone");
  await unmount();
});

test("the next card is the first the brick lists: the cards that ask come before those that await", async () => {
  gateway.on("GET /api/cards/awaiting", { cards: [waits(4, "debussy", "asks"), waits(2, "debussy")] });
  const { result, unmount } = await mountComposable(() => useCardAwaiting(ref("9"), () => "debussy"));
  await settle();
  assert.equal(result.next.value?.card.id, 4);
  await unmount();
});

test("when no other card awaits on the board, there is no next one", async () => {
  gateway.on("GET /api/cards/awaiting", { cards: [waits(1, "autre")] });
  const { result, unmount } = await mountComposable(() => useCardAwaiting(ref("9"), () => "debussy"));
  await settle();
  assert.equal(result.next.value, undefined);
  await unmount();
});

test("the order the brick lists them in (answers asked first) is kept on the open card's board", async () => {
  gateway.on("GET /api/cards/awaiting", { cards: [waits(2, "debussy"), waits(3, "debussy")] });
  const { result, unmount } = await mountComposable(() => useCardAwaiting(ref("9"), () => "debussy"));
  await settle();
  assert.deepEqual(result.others.value.map((a) => a.card.id), [2, 3]);
  assert.equal(result.next.value?.card.id, 2);
  await unmount();
});
