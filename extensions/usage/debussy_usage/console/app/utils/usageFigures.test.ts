import { test } from "node:test";
import assert from "node:assert/strict";
import { usageBlockRows, usageCommandRows, usageDepthLabel, usageHours, usagePageRows, usageScale, usageSplit, usageSurfaceRows, usageTotals, type PageFigure, type UsageFigures } from "./usageFigures.ts";

const say = {
  visits: (n: number) => `visits ${n}`,
  command: (total: number, key: number, palette: number) => `command ${total} ${key} ${palette}`,
  surface: (sent: number, abandoned: number, pct: number) => `surface ${sent} ${abandoned} ${pct}`,
};
const page = (name: string, active_ms: number, visits = 1, depth: number | null = null): PageFigure => ({ page: name, visits, active_ms, depth, clicked: [], unnamed: [], blocks: [], unseen: [] });

test("a value is scaled to the greatest of its chart, and nothing is greatest of nothing", () => {
  assert.deepEqual(usageScale([2, 4, 1]), [0.5, 1, 0.25]);
  assert.deepEqual(usageScale([0, 0]), [0, 0]);
  assert.deepEqual(usageScale([]), []);
});

test("the pages are drawn longest active time first, each with its depth and its time and visits said in full", () => {
  const rows = usagePageRows([page("index", 60_000, 1), page("cards-id", 120_000, 3, 9)], say, (s) => `${s} s`);
  assert.deepEqual(rows.map((r) => [r.name, r.parts[0]!.share, r.depth]), [["cards-id", 1, 9], ["index", 0.5, null]]);
  assert.match(rows[0]!.label, /120 s · visits 3/);
});

test("blocks seen are drawn by time seen", () => {
  const rows = usageBlockRows([{ name: "a", ms: 2000, visits: 1 }, { name: "b", ms: 1000, visits: 2 }], say, usageHours);
  assert.deepEqual(rows.map((r) => r.parts[0]!.share), [1, 0.5]);
  assert.match(rows[0]!.label, /^2 s · /);
});

test("a block's time is never raw seconds: past a minute it is minutes, past an hour hours", () => {
  const rows = usageBlockRows([{ name: "a", ms: 4_266_000, visits: 1 }, { name: "b", ms: 59_000, visits: 1 }], say, usageHours);
  assert.equal(rows[0]!.label, "1 h 11 · visits 1");
  assert.equal(rows[1]!.label, "59 s · visits 1");
  for (const row of rows) for (const [, n] of row.label.matchAll(/(\d+) s\b/g)) assert.ok(Number(n) <= 59, row.label);
});

test("an active time reads in hours, never in days; under an hour in minutes, under a minute in seconds, and a dash for none", () => {
  assert.equal(usageHours(148_980_000), "41 h 23");
  assert.equal(usageHours(3_600_000 * 5 + 60_000 * 4), "5 h 04");
  assert.equal(usageHours(12 * 60_000), "12 min");
  assert.equal(usageHours(59_000), "59 s");
  assert.equal(usageHours(40_000), "40 s");
  assert.equal(usageHours(0), "—");
});

const figures = {
  days: 2, first: "2026-11-01", last: "2026-11-02", events: 9, capped: 0, by_day: [],
  pages: [{ ...page("a", 3_600_000, 4), depth: 5 }, page("b", 1_800_000, 2)],
  commands: [{ id: "x", key: 3, palette: 2 }, { id: "y", key: 1, palette: 0 }],
  surfaces: [{ surface: "s", drafts: 5, active_ms: 0, abandoned: 2, abandoned_pct: 40, asked: 0, accepted: 0, files: 0 }, { surface: "t", drafts: 1, active_ms: 0, abandoned: 0, abandoned_pct: 0, asked: 0, accepted: 0, files: 0 }],
  widths: [], rails: [], langs: [], never: [],
} satisfies UsageFigures;

test("the totals are the sums the tiles made: active time, visits, drafts and abandoned, commands and palette", () => {
  assert.deepEqual(usageTotals(figures), { active_ms: 5_400_000, visits: 6, drafts: 6, abandoned: 2, commands: 6, palette: 2 });
});

test("the totals of nothing are nothing", () => {
  assert.deepEqual(usageTotals({ ...figures, pages: [], commands: [], surfaces: [] }), { active_ms: 0, visits: 0, drafts: 0, abandoned: 0, commands: 0, palette: 0 });
});

test("a command's bar is cut in the key and the palette, on the scale of the greatest total", () => {
  const rows = usageCommandRows([{ id: "a", key: 3, palette: 2 }, { id: "b", key: 1, palette: 0 }], say);
  assert.deepEqual(rows[0]!.parts, [{ share: 0.6, fill: "solid" }, { share: 0.4, fill: "hatch" }]);
  assert.deepEqual(rows[1]!.parts.map((p) => p.share), [0.2, 0]);
  assert.match(rows[0]!.label, /command 5 3 2/);
});

test("a surface's bar is on the scale of the surface with most drafts, cut at the abandon rate: sent solid, abandoned hatched", () => {
  const rows = usageSurfaceRows(figures.surfaces, say);
  assert.deepEqual(rows[0]!.parts, [{ share: 0.6, fill: "solid" }, { share: 0.4, fill: "hatch" }]);
  assert.deepEqual(rows[1]!.parts, [{ share: 0.2, fill: "solid" }, { share: 0, fill: "hatch" }]);
  assert.match(rows[0]!.label, /surface 3 2 40/);
});

test("nothing is drawn in a warning tone: a row's parts are solid or hatched, and an abandon is a fact", () => {
  const rows = [...usageSurfaceRows(figures.surfaces, say), ...usageCommandRows(figures.commands, say), usageSplit("x", [{ value: "a", n: 1 }, { value: "b", n: 1 }])];
  for (const row of rows) for (const part of row.parts) {
    assert.ok(["solid", "hatch"].includes(part.fill), `${row.key}: ${part.fill}`);
    assert.ok(!("tone" in part), row.key);
  }
  for (const row of [...usageSurfaceRows(figures.surfaces, say), ...usageCommandRows(figures.commands, say)]) assert.deepEqual(row.parts.map((p) => p.fill), ["solid", "hatch"]);
});

test("a block never seen is a row with no part, said unseen", () => {
  const [row] = usageBlockRows([], say, usageHours, ["rail"]);
  assert.deepEqual([row!.name, row!.parts, row!.unseen], ["rail", [], true]);
});

test("the context is segments of 100 %, each labelled with its word and count", () => {
  const row = usageSplit("Largeur", [{ value: "wide", n: 2 }, { value: "narrow", n: 2 }]);
  assert.deepEqual(row.parts.map((p) => p.share), [0.5, 0.5]);
  assert.equal(row.label, "wide 2 · narrow 2");
  assert.deepEqual(row.parts.map((p) => p.step), [1, 2]);
});

test("the gauge says the median depth out of ten, or a dash when no visit gave one", () => {
  assert.equal(usageDepthLabel(9), "9/10");
  assert.equal(usageDepthLabel(4.5), "5/10");
  assert.equal(usageDepthLabel(null), "—");
});
