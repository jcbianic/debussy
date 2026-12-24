import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, settle, startEach } from "../../../../test/composable.ts";
import { useCardsOfBoards } from "./useCardsOfBoards.ts";

startEach(import.meta.url);
const doing = (board: string, id: number) => ({ board, cards: [{ id }] });

test("the boards are asked in one call, and each has its cards", async () => {
  gateway.on("GET /api/cards/of-boards", [doing("a", 1), doing("b", 2)]);
  const { result, unmount } = await mountComposable(() => useCardsOfBoards(() => ["a", "b"], 7));
  await settle();
  assert.deepEqual(gateway.to("GET /api/cards/of-boards").map((c) => c.query), [{ board: ["a", "b"], ended_days: 7 }]);
  assert.deepEqual(result.data.value, [{ board: "a", failed: false, cards: [{ id: 1 }] }, { board: "b", failed: false, cards: [{ id: 2 }] }]);
  await unmount();
});

test("a call that fails says every board failed: no card said is then no proof it has none", async () => {
  gateway.on("GET /api/cards/of-boards", () => { throw gateway.failure(502, "injoignable"); });
  const { result, unmount } = await mountComposable(() => useCardsOfBoards(() => ["a", "b"], 7));
  await settle();
  assert.deepEqual(result.data.value, [{ board: "a", failed: true, cards: [] }, { board: "b", failed: true, cards: [] }]);
  await unmount();
});

test("no board, no call; a board that comes is asked", async () => {
  gateway.on("GET /api/cards/of-boards", [doing("c", 3)]);
  const boards = ref<string[]>([]);
  const { result, unmount } = await mountComposable(() => useCardsOfBoards(() => boards.value, 7));
  await settle();
  assert.deepEqual([result.data.value, gateway.to("GET /api/cards/of-boards").length], [[], 0]);
  boards.value = ["c"];
  await settle();
  assert.equal(result.data.value![0]!.cards[0]!.id, 3);
  await unmount();
});
