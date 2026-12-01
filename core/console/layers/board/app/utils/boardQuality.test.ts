import { test } from "node:test";
import assert from "node:assert/strict";
import { boardQualityCharts, boardQualityHot, boardQualityUsual, type BoardQuality } from "./boardQuality.ts";
import type { Schemas } from "~/utils/gateway.gen";
import { tongueOf } from "../../../../test/i18n.ts";
const FR_TONGUE = tongueOf("fr");

const point = (card: number, values: Record<string, number>) => ({ card, at: "2026-11-1" + card, commit: "abc" + card, values });
const trend = (over: Partial<BoardQuality> = {}): BoardQuality => ({ board: "flux", points: [], hot: [], hot_share: 0, time_median_s: null, usual: [], ...over });

const bare = (u: Pick<Schemas["UsualView"], "name" | "side" | "low" | "high">): Schemas["UsualView"] => ({ suite: "", range: null, points: [], ...u });
const tracked = (more: Partial<Schemas["UsualView"]> = {}): Schemas["UsualView"] => ({ name: "coverage", side: "low", low: null, high: null, suite: "fast", range: null, points: [], ...more });
const upoint = (card: number, value: number, counted = true) => ({ card, at: `2026-11-${10 + card}T10:00:00Z`, value, counted });
const rng = (low: number | null, high: number | null, n: number, need = 8) => ({ low, high, n, need });
const heights = (c: { min: number; max: number }, v: number) => (v - c.min) / (c.max - c.min);

test("a board with no measure draws no chart", () => {
  assert.deepEqual(boardQualityCharts(trend(), FR_TONGUE), []);
  assert.deepEqual(boardQualityCharts(trend({ usual: [tracked()] }), FR_TONGUE), []);
});

test("a level of the repository takes the scale of its data: 49 000 to 49 400 climbs over most of the height, from 49 000 and not 0", () => {
  const points = Array.from({ length: 10 }, (_, i) => point(i + 1, { "lines.source": 49_000 + i * (400 / 9) }));
  const [c] = boardQualityCharts(trend({ points }), FR_TONGUE);
  assert.equal(c!.key, "lines.source");
  assert.ok(Math.abs(c!.min - 49_000) < 50, `min ${c!.min}`);
  const [first, last] = [c!.series[0]!.pieces[0]![0]!, c!.series[0]!.pieces[0]!.at(-1)!];
  assert.ok((last.v - first.v) / (c!.max - c!.min) > 0.5);
  assert.equal(c!.band, null);
  assert.deepEqual([c!.label, c!.last, c!.gap], ["Lignes de source", "49 400", "+400"]);
  assert.equal(c!.series[0]!.pieces[0]![0]!.label, "#1 · 49 000");
  assert.deepEqual([c!.from, c!.to], ["#1", "#10"]);   // what the gap tooltip names: cards, not stamps
});

test("a tracked figure has its band, kept a quarter of the height at least: the farthest value rests at the edge, its exact figure in its label and in the table", () => {
  const points = [upoint(1, 82), upoint(2, 85), upoint(3, 88), upoint(4, 5)];
  const [c] = boardQualityCharts(trend({ usual: [tracked({ range: rng(80, 90, 14), points })] }), FR_TONGUE);
  assert.deepEqual(c!.band, { low: 80, high: 90 });
  assert.ok((90 - 80) / (c!.max - c!.min) >= 0.25);
  const out = c!.series[0]!.pieces[0]!.find((p) => p.id === 4)!;
  assert.ok(out.v < c!.min, "it lies beyond the domain, which the chart puts at the edge");
  assert.equal(out.label, "#4 · 5 %");
  assert.ok(c!.rows.some((r) => r.card === "4" && r.value === "5 %"));
  assert.match(c!.range, /80 – 90 %.*n 14/);
});

test("a band whose low is its high is a line, over points all at 0: the domain is not flat, nothing is NaN", () => {
  const [c] = boardQualityCharts(trend({ usual: [tracked({ name: "debts", range: rng(0, 0, 12), points: [upoint(1, 0), upoint(2, 0)] })] }), FR_TONGUE);
  assert.ok(c!.max > c!.min);
  assert.deepEqual(c!.band, { low: 0, high: 0 });
  for (const n of [c!.min, c!.max, ...c!.grid]) assert.ok(Number.isFinite(n));
});

test("with fewer than eight values there is no band, and the note says how many there are, in each language", () => {
  const t = trend({ usual: [tracked({ range: rng(null, null, 5), points: [upoint(1, 80), upoint(2, 84)] })] });
  const [fr] = boardQualityCharts(t, FR_TONGUE);
  assert.equal(fr!.band, null);
  assert.equal(fr!.note, "histoire insuffisante (5/8)");
  assert.equal(boardQualityCharts(t, tongueOf("en"))[0]!.note, "insufficient history (5/8)");
});

test("the number of values a range needs is read from the range itself, not copied", () => {
  const t = trend({ usual: [tracked({ range: rng(null, null, 5, 10), points: [upoint(1, 80), upoint(2, 84)] })] });
  assert.equal(boardQualityCharts(t, FR_TONGUE)[0]!.note, "histoire insuffisante (5/10)");
});

test("a point that does not count is hollow and says so; a figure without trend (the cost) draws nothing", () => {
  const points = [upoint(1, 80), upoint(2, 81, false), upoint(3, 82)];
  const t = trend({ usual: [tracked({ range: rng(null, null, 2), points }), tracked({ name: "cost", range: null, points: [] })] });
  const charts = boardQualityCharts(t, FR_TONGUE);
  assert.equal(charts.length, 1);
  const pts = charts[0]!.series[0]!.pieces[0]!;
  assert.deepEqual(pts.map((p) => p.hollow), [false, true, false]);
  assert.match(pts[1]!.label!, /non comptée/);
  assert.equal(charts[0]!.rows[1]!.status, "non comptée");
  assert.equal(charts[0]!.suite, "suite rapide");
});

test("a fixed target on one side is a band that runs to the edge of the scale", () => {
  const points = [upoint(1, 70), upoint(2, 90), upoint(3, 85)];
  const [c] = boardQualityCharts(trend({ usual: [tracked({ low: 80, range: rng(80, null, 0), points })] }), FR_TONGUE);
  assert.equal(c!.band!.low, 80);
  assert.equal(c!.band!.high, c!.max);
  assert.ok(heights(c!, 80) > 0 && heights(c!, 80) < 1);
});

test("the hot spots say what weighs them, and their group its share", () => {
  const t = trend({ hot: [{ path: "a.py", cards: 16, lines: 1704 }, { path: "b.py", cards: 2, lines: 40 }], hot_share: 0.55 });
  const hot = boardQualityHot(t, FR_TONGUE);
  assert.deepEqual(hot.spots.map((h) => [h.path, h.weight]), [["a.py", "16 × 1 704"], ["b.py", "2 × 40"]]);
  assert.equal(hot.share, "55 %");
  assert.deepEqual(boardQualityHot(trend(), FR_TONGUE), { spots: [], share: "" });
});

const NAMES: Schemas["UsualView"]["name"][] = ["cost", "lead", "stay", "lines", "concentration", "hotspots", "coverage", "tests", "complexity", "debts", "structure"];
const FR_LABELS = ["Coût", "Délai", "Séjour", "Lignes nettes", "Gros fichiers qui grossissent", "Points chauds touchés", "Couverture du patch", "Tests ajoutés", "Fonctions complexes", "Dettes déclarées", "Mouvements de structure"];
const EN_LABELS = ["Cost", "Lead time", "Stay", "Net lines", "Large files that grow", "Hot spots touched", "Patch coverage", "Tests added", "Complex functions", "Declared debts", "Structure moves"];

test("each of the eleven names has its label, in French and in English", () => {
  const t = trend({ usual: NAMES.map((name) => bare({ name, side: "both", low: null, high: null })) });
  assert.deepEqual(boardQualityUsual(t, FR_TONGUE).map((u) => u.label), FR_LABELS);
  assert.deepEqual(boardQualityUsual(t, tongueOf("en")).map((u) => u.label), EN_LABELS);
});

test("a tracked figure says its side and its targets, the percent on the coverage alone, nothing without a target", () => {
  const t = trend({ usual: [
    bare({ name: "coverage", side: "low", low: 80, high: null }),
    bare({ name: "debts", side: "high", low: null, high: 5 }),
    bare({ name: "coverage", side: "both", low: 80, high: 95 }),
    bare({ name: "tests", side: "both", low: null, high: null }),
  ] });
  assert.deepEqual(boardQualityUsual(t, FR_TONGUE).map((u) => [u.side, u.targets]), [["côté bas", "≥ 80 %"], ["côté haut", "≤ 5"], ["les deux côtés", "80 – 95 %"], ["les deux côtés", ""]]);
  assert.equal(boardQualityUsual(t, tongueOf("en"))[0]!.side, "low side");
});

test("no tracked figure gives an empty list", () => {
  assert.deepEqual(boardQualityUsual(trend(), FR_TONGUE), []);
});
