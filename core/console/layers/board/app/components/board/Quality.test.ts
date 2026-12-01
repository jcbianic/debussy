import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Quality from "./Quality.vue";

const point = (card: number, source: number) => ({ card, at: "2026-11-0" + card, commit: "c" + card, values: { "lines.source": source, "debts.lists": 90 } });
const trend = { board: "flux", points: [point(1, 1000), point(2, 1100)], hot: [{ path: "card/service.py", cards: 16, lines: 1704 }], hot_share: 0.55, time_median_s: 412, usual: [] };

test("each series says its last value and its gap and draws a line with a point per card; the hot spots and the median time follow", async () => {
  const { findAll, find } = await mount(Quality, { trend });
  const series = findAll("[data-test=quality-series]");
  assert.equal(series.length, 2);
  assert.match(series[0]!.textContent!, /Lignes de source/);
  assert.match(series[0]!.textContent!, /1 100/);
  assert.match(series[0]!.textContent!, /\+100/);
  assert.equal(series[0]!.querySelectorAll(".line-chart__point").length, 2);
  assert.equal(series[0]!.querySelectorAll("[data-test=bar]").length, 0);
  assert.match(find("[data-test=quality-hot]")!.textContent!, /card\/service\.py.*16 × 1 704/);
  assert.match(find("[data-test=quality-hot-share]")!.textContent!, /55 %/);
  assert.match(find("[data-test=quality-time]")!.textContent!, /7 min/);
});

test("a point asks for its card: the chart's pick is the presenter's", async () => {
  const { findAll, emitted } = await mount(Quality, { trend });
  findAll(".line-chart__point")[1]!.dispatchEvent(new MouseEvent("click", { bubbles: true }));
  assert.deepEqual(emitted.pick, [[2]]);
});

test("a tracked figure draws its band, its range and its suite; one with too little history says so, and neither judges", async () => {
  const points = Array.from({ length: 3 }, (_, i) => ({ card: i + 1, at: `2026-11-0${i + 1}T10:00:00Z`, value: 80 + i, counted: i !== 1 }));
  const full = { name: "coverage" as const, side: "low" as const, low: null, high: null, suite: "fast" as const, range: { low: 79, high: 91, n: 14, need: 8 }, points };
  const short = { ...full, name: "tests" as const, range: { low: null, high: null, n: 5, need: 8 } };
  const { find, findAll } = await mount(Quality, { trend: { ...trend, points: [], hot: [], time_median_s: null, usual: [full, short] } });
  const [a, b] = findAll("[data-test=quality-series]");
  assert.equal(a!.querySelectorAll(".line-chart__band").length, 1);
  assert.match(a!.textContent!, /suite rapide/);
  assert.match(a!.textContent!, /plage habituelle 79 – 91 % \(n 14\)/);
  assert.equal(a!.querySelectorAll(".line-chart__point--hollow").length, 1);
  assert.equal(b!.querySelectorAll(".line-chart__band").length, 0);
  assert.match(b!.textContent!, /histoire insuffisante \(5\/8\)/);
  const html = find("[data-test=quality-series]")!.parentElement!.innerHTML;
  assert.doesNotMatch(html, /hors plage|anomalie|seuil|class="[^"]*(warn|alert|danger|error)/i);
});

test("a table doubles each chart for a screen reader, hidden from the eye", async () => {
  const { find } = await mount(Quality, { trend });
  const table = find("[data-test=quality-table]")!;
  assert.ok(table.classList.contains("sr-only"));
  assert.match(table.textContent!, /Carte.*Valeur/);
  assert.match(table.textContent!, /1 000/);
  assert.equal(table.querySelectorAll("tbody tr").length, 4);   // two series, two cards each
});

test("no read yet, then a board with no measured card, each says so", async () => {
  assert.match((await mount(Quality, { trend: null })).find("[data-test=quality-none]")!.textContent!, /pas encore lue/);
  const empty = await mount(Quality, { trend: { ...trend, points: [], hot: [], time_median_s: null } });
  assert.match(empty.find("[data-test=quality-none]")!.textContent!, /Aucune carte mesurée/);
  assert.equal(empty.find("[data-test=quality-hot]"), null);
});

const usual = [{ name: "coverage" as const, side: "low" as const, low: 80, high: null }];

test("the tracked figures lead the fold, with the empty message of the trend below when no card is measured", async () => {
  const none = await mount(Quality, { trend: { ...trend, usual: [] } });
  assert.equal(none.find("[data-test=quality-usual]"), null);
  const bare = await mount(Quality, { trend: { ...trend, points: [], hot: [], time_median_s: null, usual } });
  assert.match(bare.find("[data-test=quality-usual]")!.textContent!, /Couverture du patch.*côté bas.*≥ 80 %/);
  assert.match(bare.find("[data-test=quality-none]")!.textContent!, /Aucune carte mesurée/);
  const full = await mount(Quality, { trend: { ...trend, usual } });
  const html = full.find("[data-test=quality-usual]")!.compareDocumentPosition(full.find("[data-test=quality-series]")!);
  assert.ok(html & 4); // the series follow the list
});
