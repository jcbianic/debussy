import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, settle, shallowRef, startEach, tick } from "../../../../test/composable.ts";
import { useBoardDrains } from "./useBoardDrains.ts";

startEach(import.meta.url);

const DRAIN = { column: "build", cards: 12, exits: 30, places: 2, median: 10_800, seconds: 64_800 };
const STAYS = { board: "flux", board_name: "Flux", since: "2026-10-23T00:00:00Z", until: "2026-11-22T00:00:00Z", states: [], drains: [DRAIN] };

test("a board with no column that drains reads nothing: no call to the stays", async () => {
  gateway.on("GET /api/cards/board/flux/stays", STAYS);
  const { result, unmount } = await mountComposable(() => useBoardDrains(shallowRef("flux"), () => false, Promise.resolve()));
  await settle();
  assert.equal(gateway.to("GET /api/cards/board/flux/stays").length, 0);
  assert.deepEqual(result.drains.value, []);
  await unmount();
});

test("the drains are read once when a column asks, and never again: not on a change of the ledger, not at the tick", async () => {
  gateway.on("GET /api/cards/board/flux/stays", STAYS);
  const wanted = shallowRef(false);
  const { result, unmount } = await mountComposable(() => useBoardDrains(shallowRef("flux"), () => wanted.value, Promise.resolve()));
  await settle();
  wanted.value = true;
  await settle();
  assert.deepEqual(result.drains.value, [DRAIN]);
  await tick(600_000);
  wanted.value = false;
  wanted.value = true;
  await settle();
  assert.equal(gateway.to("GET /api/cards/board/flux/stays").length, 1);
  await unmount();
});

test("another board is read again; a failed read says why and keeps no drain", async () => {
  gateway.on("GET /api/cards/board/flux/stays", STAYS);
  const id = shallowRef("flux");
  const { result, unmount } = await mountComposable(() => useBoardDrains(id, () => true, Promise.resolve()));
  await settle();
  gateway.on("GET /api/cards/board/ghost/stays", () => { throw gateway.failure(404, "introuvable"); });
  id.value = "ghost";
  await settle();
  assert.deepEqual(result.drains.value, []);
  assert.ok(result.reading.failure.value);
  await unmount();
});

test("638:C3 nothing is asked until what the page reads has answered, then once", async () => {
  gateway.on("GET /api/cards/board/flux/stays", STAYS);
  let answered!: () => void;
  const after = new Promise<void>((ok) => { answered = ok; });
  const { result, unmount } = await mountComposable(() => useBoardDrains(shallowRef("flux"), () => true, after));
  await settle();
  assert.equal(gateway.to("GET /api/cards/board/flux/stays").length, 0);
  answered();
  await settle();
  assert.equal(gateway.to("GET /api/cards/board/flux/stays").length, 1);
  assert.deepEqual(result.drains.value, [DRAIN]);
  await unmount();
});

test("638:C3 a page left before its reads answered asks for nothing", async () => {
  gateway.on("GET /api/cards/board/flux/stays", STAYS);
  let answered!: () => void;
  const after = new Promise<void>((ok) => { answered = ok; });
  const { unmount } = await mountComposable(() => useBoardDrains(shallowRef("flux"), () => true, after));
  await unmount();
  answered();
  await settle();
  assert.equal(gateway.to("GET /api/cards/board/flux/stays").length, 0);
});

test("638:C3 a board left before the reads answered is not asked for", async () => {
  gateway.on("GET /api/cards/board/flux/stays", STAYS);
  gateway.on("GET /api/cards/board/other/stays", STAYS);
  let answered!: () => void;
  const after = new Promise<void>((ok) => { answered = ok; });
  const id = shallowRef("flux");
  const { unmount } = await mountComposable(() => useBoardDrains(id, () => true, after));
  id.value = "other";
  await settle();
  answered();
  await settle();
  assert.equal(gateway.to("GET /api/cards/board/flux/stays").length, 0);
  assert.equal(gateway.to("GET /api/cards/board/other/stays").length, 1);
  await unmount();
});
