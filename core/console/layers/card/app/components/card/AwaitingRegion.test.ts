import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { gateway, settle, startEach } from "../../../../../test/composable.ts";
import { detail } from "../../../test/fixtures.ts";
import AwaitingRegion from "./AwaitingRegion.vue";

startEach(import.meta.url);

const waits = (id: number) => ({ card: { id, board: "debussy", title: `Carte ${id}` }, word: "awaits", since: "2026-11-11T10:00:00Z", late: false, why: "" });

test("the region counts what awaits on the card's board, that board's alone, and leads to the next", async () => {
  gateway.on("GET /api/cards/7", detail({ card: { ...detail().card, id: 7, board: "debussy" } }));
  gateway.on("GET /api/cards/awaiting", { cards: [waits(7), waits(8)], boards: { debussy: { board: "debussy", total: 2, asks: 0, awaits: 2, failed: 0, verdict: 0 } } });
  const { find, unmount } = await mount(AwaitingRegion, { card: "7" });
  await settle();
  const pill = find("[data-test=card-awaiting]")!;
  assert.deepEqual([pill.textContent?.trim(), pill.getAttribute("href")], ["À vous : 2 · suivante →", "/cards/8"]);
  assert.deepEqual(gateway.to("GET /api/cards/awaiting").map((c) => (c as { query?: unknown }).query), [{ board: "debussy" }]);
  unmount();
});
