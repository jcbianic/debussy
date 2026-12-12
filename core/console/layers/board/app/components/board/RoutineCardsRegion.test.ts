// The region of a routine's cards (ADR 0104 D3) on the fake gateway: given a board and a routine, it reads them and hands what it read to its slot.
import { test } from "node:test";
import assert from "node:assert/strict";
import { h } from "vue";
import { mount } from "../../../../../test/mount.ts";
import { gateway, settle, startEach } from "../../../../../test/composable.ts";
import RoutineCardsRegion from "./RoutineCardsRegion.vue";

startEach(import.meta.url);

test("470:C4 the region asks GET /api/cards?board&routine&all=true&limit=10 and hands its slot the cards and the total", async () => {
  gateway.on("GET /api/cards", { cards: [{ id: 51 }], total: 47, activity: {} });
  const { find } = await mount(RoutineCardsRegion, { board: "flux", routine: "hygiene" }, { default: (s: { cards: { id: number }[]; total: number }) => h("p", { "data-test": "got" }, JSON.stringify([s.cards.map((c) => c.id), s.total])) } as never);
  await settle();
  assert.deepEqual(gateway.to("GET /api/cards").map((c) => c.query), [{ board: "flux", routine: "hygiene", all: true, limit: 10 }]);
  assert.equal(find("[data-test=got]")!.textContent, "[[51],47]");
});
