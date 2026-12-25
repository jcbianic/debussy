import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, nuxt, startEach } from "../../../../test/composable.ts";
import { useBoardRoutineCards } from "./useBoardRoutineCards.ts";

startEach(import.meta.url);

const listing = { cards: [{ id: 51, title: "T", state: "todo", archived_at: null, created_at: "2026-11-19T04:12:00Z" }], total: 47, activity: { "51": { word: "running" } }, out: 0, outs: {}, has_out: false, board_name: "", state_label: "" };

test("reads the routine's cards of the board, archived ones too, ten at most, under one key; nothing without a routine", async () => {
  gateway.on("GET /api/cards", listing);
  const some = await mountComposable(() => { const read = useBoardRoutineCards("flux", "hygiene"); assert.equal(read.cards.value, null, "said before they are read"); return read; });
  await some.result.ready;
  assert.deepEqual(gateway.to("GET /api/cards").map((c) => c.query), [{ board: "flux", routine: "hygiene", all: true, limit: 10 }]);
  assert.deepEqual([some.result.cards.value!.map((c) => c.id), some.result.total.value], [[51], 47]);
  assert.deepEqual([...nuxt.data.keys()].filter((k) => k.startsWith("board-routine-cards")), ["board-routine-cards-flux-hygiene"]);
  await some.unmount();
  const none = await mountComposable(() => useBoardRoutineCards("flux", ""));
  await none.result.ready;
  assert.equal(gateway.to("GET /api/cards").length, 1);
  assert.deepEqual([none.result.cards.value, none.result.total.value], [[], 0]);
  await none.unmount();
});
