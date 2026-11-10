import { test, beforeEach, afterEach } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, settle, start, stop } from "../../../../test/composable.ts";
import { useBoard } from "./useBoard.ts";

beforeEach(start);
afterEach(stop);

const cards = (capacity: number) => ({ board: "b1", columns: [], strays: [], total: 0, turns: { capacity, active: [1], queue: [2] } });
const open = async (capacity = 1) => {
  gateway.on("GET /api/boards/b1", { board: { id: "b1" }, definition: "" });
  gateway.on("GET /api/cards/board/b1", cards(capacity));
  return mountComposable(() => useBoard(ref("b1")));
};

test("the capacity is set to the value asked and the board read again follows it", async () => {
  const { result, unmount } = await open();
  assert.equal(result.turns.value.capacity, 1);
  gateway.on("PUT /api/boards/b1/capacity", { board: "b1", capacity: 2 });
  gateway.on("GET /api/cards/board/b1", cards(2));
  await result.setCapacity(2);
  assert.deepEqual(gateway.to("PUT /api/boards/b1/capacity")[0]?.body, { value: 2 });
  assert.equal(result.turns.value.capacity, 2);
  await unmount();
});

test("a refused capacity is said and the board stays as it was", async () => {
  const { result, unmount } = await open();
  gateway.on("PUT /api/boards/b1/capacity", () => { throw gateway.failure(422, "capacité invalide"); });
  await result.setCapacity(100);
  assert.match(result.capacitating.failure.value, /capacité invalide/);
  assert.equal(result.turns.value.capacity, 1);
  await unmount();
});

test("a state's capacity is set with its state, and the lines of the board read again follow it", async () => {
  const { result, unmount } = await open();
  assert.deepEqual(result.stateLines.value, {});
  gateway.on("PUT /api/boards/b1/capacity", { board: "b1", capacity: 1, state: "landing" });
  gateway.on("GET /api/cards/board/b1", { ...cards(1), state_lines: { landing: { capacity: 1, placed: [1], queue: [2], paused: false } } });
  await result.setStateCapacity("landing", 1);
  assert.deepEqual(gateway.to("PUT /api/boards/b1/capacity")[0]?.body, { value: 1, state: "landing" });
  assert.deepEqual(result.stateLines.value.landing?.queue, [2]);
  await unmount();
});

test("a state is paused or resumed by its name and the lines of the board read again follow it", async () => {
  const { result, unmount } = await open();
  gateway.on("PUT /api/boards/b1/pause", { board: "b1", state: "landing", paused: true });
  gateway.on("GET /api/cards/board/b1", { ...cards(1), state_lines: { landing: { capacity: 0, placed: [], queue: [2], paused: true } } });
  await result.setStatePause("landing", true);
  assert.deepEqual(gateway.to("PUT /api/boards/b1/pause")[0]?.body, { state: "landing", paused: true });
  assert.equal(result.stateLines.value.landing?.paused, true);
  gateway.on("PUT /api/boards/b1/pause", () => { throw gateway.failure(422, "état inconnu"); });
  await result.setStatePause("nulle", true);
  assert.match(result.capacitating.failure.value, /état inconnu/);
  await unmount();
});

test("a text searched reads the board's cards again with it, and an empty one asks for no filter", async () => {
  gateway.on("GET /api/boards/b1", { board: { id: "b1" }, definition: "" });
  gateway.on("GET /api/cards/board/b1", cards(0));
  const search = ref("");
  const { result, unmount } = await mountComposable(() => useBoard(ref("b1"), search));
  assert.deepEqual(gateway.to("GET /api/cards/board/b1").at(-1)?.query ?? {}, {});
  gateway.on("GET /api/cards/board/b1", { ...cards(0), total: 1 });
  search.value = "tableau";
  await settle();
  assert.deepEqual(gateway.to("GET /api/cards/board/b1").at(-1)?.query, { query: "tableau" });
  assert.equal(result.count.value, 1);
  await unmount();
});
