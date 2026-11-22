import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, settle, shallowRef, startEach, tick } from "../../../../test/composable.ts";
import { useBoardStays } from "./useBoardStays.ts";

startEach(import.meta.url);

const STAYS = { board: "flux", board_name: "Flux", since: "2026-10-23T00:00:00Z", until: "2026-11-22T00:00:00Z", states: [] };
const STATS = { board: "flux", by_type: [] };

test("the stays and the stats are read once, and never again at the tick: the read replays every journal", async () => {
  gateway.on("GET /api/cards/board/flux/stays", STAYS);
  gateway.on("GET /api/cards/board/flux/stats", STATS);
  const { result, unmount } = await mountComposable(() => useBoardStays(shallowRef("flux")));
  await settle();
  assert.deepEqual(result.stays.value, STAYS);
  assert.deepEqual(result.stats.value, STATS);
  await tick(600_000);
  assert.equal(gateway.to("GET /api/cards/board/flux/stays").length, 1);
  assert.equal(gateway.to("GET /api/cards/board/flux/stats").length, 1);
  await unmount();
});

test("another board is read again, and a failed read says why and keeps nothing", async () => {
  gateway.on("GET /api/cards/board/flux/stays", STAYS);
  gateway.on("GET /api/cards/board/flux/stats", STATS);
  const id = shallowRef("flux");
  const { result, unmount } = await mountComposable(() => useBoardStays(id));
  await settle();
  gateway.on("GET /api/cards/board/ghost/stays", () => { throw gateway.failure(404, "introuvable"); });
  gateway.on("GET /api/cards/board/ghost/stats", STATS);
  id.value = "ghost";
  await settle();
  assert.equal(result.stays.value, null);
  assert.ok(result.reading.failure.value);
  await unmount();
});
