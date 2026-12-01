import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { gateway, nuxt, reset } from "../../../../../test/nuxt.ts";
import QualityRegion from "./QualityRegion.vue";

const TREND = {
  board: "flux", hot: [], hot_share: 0, time_median_s: null, range_min: 8, usual: [],
  points: [{ card: 7, at: "2026-11-01T10:00:00Z", commit: "a", values: { "lines.source": 100 } }, { card: 8, at: "2026-11-02T10:00:00Z", commit: "b", values: { "lines.source": 110 } }],
};

test("the region reads its board's trend when its fold opens, and a click on a point goes to its card", async () => {
  reset();
  gateway.on("GET /api/cards/board/flux/quality", TREND);
  const { find, findAll } = await mount(QualityRegion, { board: "flux" });
  assert.equal(gateway.to("GET /api/cards/board/flux/quality").length, 0);
  (find(".fold__head") as HTMLElement).click();
  for (let i = 0; i < 40 && !findAll(".line-chart__point").length; i++) await new Promise((r) => setTimeout(r, 10));
  assert.equal(gateway.to("GET /api/cards/board/flux/quality").length, 1);
  findAll(".line-chart__point")[1]!.dispatchEvent(new MouseEvent("click", { bubbles: true }));
  assert.deepEqual(nuxt.navigations, ["/cards/8"]);
});
