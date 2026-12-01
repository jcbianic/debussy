import { test } from "node:test";
import assert from "node:assert/strict";
import { boardQualityHot, boardQualitySeries, boardQualityUsual, type BoardQuality } from "./boardQuality.ts";
import type { Schemas } from "~/utils/gateway.gen";
import { tongueOf } from "../../../../test/i18n.ts";
const FR_TONGUE = tongueOf("fr");

const point = (card: number, values: Record<string, number>) => ({ card, at: "2026-11-1" + card, commit: "abc" + card, values });
const trend = (over: Partial<BoardQuality> = {}): BoardQuality => ({ board: "flux", points: [], hot: [], hot_share: 0, time_median_s: null, usual: [], ...over });

test("a series gives its last value, its gap over the window and a bar per point that has it", () => {
  const t = trend({ points: [point(1, { "lines.source": 1000, "coverage.total": 97.5 }), point(2, { "lines.source": 1200 }), point(3, { "lines.source": 1100, "coverage.total": 98.25 })] });
  const [lines, coverage] = boardQualitySeries(t, FR_TONGUE);
  assert.deepEqual([lines!.label, lines!.last, lines!.gap], ["Lignes de source", "1 100", "+100"]);
  assert.deepEqual(lines!.bars.map((b) => [b.key, b.value]), [[1, 1000], [2, 1200], [3, 1100]]);
  assert.deepEqual([coverage!.last, coverage!.gap, coverage!.bars.length], ["98,3 %", "+0,8 pt", 2]);
});

test("a figure no point gives is absent from the series, never 0; a fall wears the minus sign", () => {
  const t = trend({ points: [point(1, { "debts.lists": 92 }), point(2, { "debts.lists": 90 })] });
  const rows = boardQualitySeries(t, FR_TONGUE);
  assert.deepEqual(rows.map((r) => r.key), ["debts.lists"]);
  assert.equal(rows[0]!.gap, "−2");
  assert.deepEqual(boardQualitySeries(trend(), FR_TONGUE), []);
});

test("a single point has no gap to say", () => {
  assert.equal(boardQualitySeries(trend({ points: [point(1, { "lines.test": 5 })] }), FR_TONGUE)[0]!.gap, "—");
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
  const t = trend({ usual: NAMES.map((name) => ({ name, side: "both" as const, low: null, high: null })) });
  assert.deepEqual(boardQualityUsual(t, FR_TONGUE).map((u) => u.label), FR_LABELS);
  assert.deepEqual(boardQualityUsual(t, tongueOf("en")).map((u) => u.label), EN_LABELS);
});

test("a tracked figure says its side and its targets, the percent on the coverage alone, nothing without a target", () => {
  const t = trend({ usual: [
    { name: "coverage", side: "low", low: 80, high: null },
    { name: "debts", side: "high", low: null, high: 5 },
    { name: "coverage", side: "both", low: 80, high: 95 },
    { name: "tests", side: "both", low: null, high: null },
  ] });
  assert.deepEqual(boardQualityUsual(t, FR_TONGUE).map((u) => [u.side, u.targets]), [["côté bas", "≥ 80 %"], ["côté haut", "≤ 5"], ["les deux côtés", "80 – 95 %"], ["les deux côtés", ""]]);
  assert.equal(boardQualityUsual(t, tongueOf("en"))[0]!.side, "low side");
});

test("no tracked figure gives an empty list", () => {
  assert.deepEqual(boardQualityUsual(trend(), FR_TONGUE), []);
});
