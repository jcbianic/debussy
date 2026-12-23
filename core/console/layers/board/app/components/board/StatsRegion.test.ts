import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { gateway, settle, startEach } from "../../../../../test/composable.ts";
import StatsRegion from "./StatsRegion.vue";

startEach(import.meta.url);

const STATS = {
  board: "flux", cost_24h_usd: 1.5, cost_7d_usd: 4, cost_usd: 12, budget_per_card_usd: 2, delivery_median_s: 7500, failure_rate: 0.25, delivered: 3, failed: 1, running: 2, by_type: [],
};

test("the figures are read once as their section is drawn, and lead to the stays; what the page asks for last is told of the read", async () => {
  let answer!: (v: unknown) => void;
  let answered = false;
  gateway.on("GET /api/cards/board/flux/stats", () => new Promise((ok) => { answer = ok; }));
  const { find, emitted, unmount } = await mount(StatsRegion, { board: "flux" });
  void (emitted.asked![0]![0] as Promise<unknown>).then(() => { answered = true; });
  await settle();
  assert.deepEqual([!!find("[data-test=board-stats-none]"), !!find("[data-test=board-stats]"), answered], [true, false, false]);
  answer(STATS);
  await settle();
  assert.deepEqual([!!find("[data-test=board-stats-none]"), !!find("[data-test=board-stats]"), answered], [false, true, true]);
  assert.equal(find("[data-test=board-stats-stays]")!.getAttribute("href"), "/boards/flux/stats");
  assert.equal(gateway.to("GET /api/cards/board/flux/stats").length, 1);
  unmount();
});
