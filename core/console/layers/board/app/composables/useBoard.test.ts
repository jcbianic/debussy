import { test, beforeEach, afterEach } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, start, stop, tick } from "../../../../test/composable.ts";
import { useBoard } from "./useBoard.ts";

beforeEach(start);
afterEach(stop);

const cards = (capacity: number) => ({ board: "b1", columns: [], strays: [], total: 0, turns: { capacity, active: [1], queue: [2] } });
const open = async (capacity = 1) => {
  gateway.on("GET /api/boards/b1", { board: { id: "b1" }, definition: "" });
  gateway.on("GET /api/cards/board/b1", cards(capacity));
  return mountComposable(() => useBoard(ref("b1")));
};

test("the lever starts at the board's capacity; a value moved is previewed by the brick, and back at the capacity the preview is dropped", async () => {
  const { result, unmount } = await open();
  assert.equal(result.draft.value, 1);
  gateway.on("GET /api/cards/board/b1/preview", { capacity: 3, active: 1, starts: 1, over: 0 });
  result.draft.value = 3;
  await tick(5);
  assert.deepEqual(gateway.to("GET /api/cards/board/b1/preview")[0]?.query, { value: 3 });
  assert.equal(result.preview.value?.starts, 1);
  result.draft.value = 1;
  await tick(5);
  assert.equal(result.preview.value, null);
  await unmount();
});

test("the lever's value is set as the capacity, and the board read again follows it", async () => {
  const { result, unmount } = await open();
  gateway.on("GET /api/cards/board/b1/preview", { capacity: 2, active: 1, starts: 1, over: 0 });
  gateway.on("PUT /api/boards/b1/capacity", { board: "b1", capacity: 2 });
  result.draft.value = 2;
  await tick(5);
  gateway.on("GET /api/cards/board/b1", cards(2));
  await result.setCapacity();
  assert.deepEqual(gateway.to("PUT /api/boards/b1/capacity")[0]?.body, { value: 2 });
  assert.equal(result.turns.value.capacity, 2);
  assert.equal(result.draft.value, 2);
  assert.equal(result.preview.value, null);   // the capacity is the draft: nothing to preview
  await unmount();
});

test("a refused capacity is said and keeps the lever where it was", async () => {
  const { result, unmount } = await open();
  gateway.on("GET /api/cards/board/b1/preview", { capacity: 2, active: 1, starts: 1, over: 0 });
  gateway.on("PUT /api/boards/b1/capacity", () => { throw gateway.failure(422, "capacité invalide"); });
  result.draft.value = 2;
  await tick(5);
  await result.setCapacity();
  assert.match(result.capacitating.failure.value, /capacité invalide/);
  assert.equal(result.draft.value, 2);
  await unmount();
});
