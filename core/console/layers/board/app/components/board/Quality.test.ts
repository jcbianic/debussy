import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Quality from "./Quality.vue";

const point = (card: number, source: number) => ({ card, at: "2026-11-0" + card, commit: "c" + card, values: { "lines.source": source, "debts.lists": 90 } });
const trend = { board: "flux", points: [point(1, 1000), point(2, 1100)], hot: [{ path: "card/service.py", cards: 16, lines: 1704 }], hot_share: 0.55, time_median_s: 412 };

test("each series says its last value and its gap and draws a bar per card; the hot spots and the median time follow", async () => {
  const { findAll, find } = await mount(Quality, { trend });
  const series = findAll("[data-test=quality-series]");
  assert.equal(series.length, 2);
  assert.match(series[0]!.textContent!, /Lignes de source/);
  assert.match(series[0]!.textContent!, /1 100/);
  assert.match(series[0]!.textContent!, /\+100/);
  assert.equal(series[0]!.querySelectorAll("[data-test=bar]").length, 2);
  assert.match(find("[data-test=quality-hot]")!.textContent!, /card\/service\.py.*16 × 1 704/);
  assert.match(find("[data-test=quality-hot-share]")!.textContent!, /55 %/);
  assert.match(find("[data-test=quality-time]")!.textContent!, /7 min/);
});

test("no read yet, then a board with no measured card, each says so", async () => {
  assert.match((await mount(Quality, { trend: null })).find("[data-test=quality-none]")!.textContent!, /pas encore lue/);
  const empty = await mount(Quality, { trend: { ...trend, points: [], hot: [], time_median_s: null } });
  assert.match(empty.find("[data-test=quality-none]")!.textContent!, /Aucune carte mesurée/);
  assert.equal(empty.find("[data-test=quality-hot]"), null);
});
