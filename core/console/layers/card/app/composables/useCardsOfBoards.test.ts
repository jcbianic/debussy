import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, settle, startEach } from "../../../../test/composable.ts";
import { useCardsOfBoards } from "./useCardsOfBoards.ts";

startEach(import.meta.url);
const listing = (id: number) => ({ cards: [{ id }], total: 1, activity: {}, board_name: "", state_label: "" });

test("the boards are asked in one call, and each has its listing", async () => {
  gateway.on("GET /api/cards/of-boards", [listing(1), listing(2)]);
  const { result, unmount } = await mountComposable(() => useCardsOfBoards(() => ["a", "b"]));
  await settle();
  assert.deepEqual(gateway.to("GET /api/cards/of-boards").map((c) => c.query), [{ board: ["a", "b"], limit: 200 }]);
  assert.deepEqual(result.data.value!.map((x) => [x.board, x.failed, x.listing?.cards[0]!.id]), [["a", false, 1], ["b", false, 2]]);
  await unmount();
});

test("a call that fails says every board failed: no card listed is then no proof it has none", async () => {
  gateway.on("GET /api/cards/of-boards", () => { throw gateway.failure(502, "injoignable"); });
  const { result, unmount } = await mountComposable(() => useCardsOfBoards(() => ["a", "b"]));
  await settle();
  assert.deepEqual(result.data.value, [{ board: "a", failed: true, listing: null }, { board: "b", failed: true, listing: null }]);
  await unmount();
});

test("no board, no call; a board that comes is asked", async () => {
  gateway.on("GET /api/cards/of-boards", [listing(3)]);
  const boards = ref<string[]>([]);
  const { result, unmount } = await mountComposable(() => useCardsOfBoards(() => boards.value));
  await settle();
  assert.deepEqual([result.data.value, gateway.to("GET /api/cards/of-boards").length], [[], 0]);
  boards.value = ["c"];
  await settle();
  assert.equal(result.data.value![0]!.listing!.cards[0]!.id, 3);
  await unmount();
});
