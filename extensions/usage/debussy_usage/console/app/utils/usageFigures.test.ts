import { test } from "node:test";
import assert from "node:assert/strict";
import { usageBlockRows, usageCommandRows, usageDepthLabel, usagePageRows, usageScale, usageSplit, usageSurfaceRows, type PageFigure } from "./usageFigures.ts";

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
  const rows = usageBlockRows([{ name: "a", ms: 2000, visits: 1 }, { name: "b", ms: 1000, visits: 2 }], say);
  assert.deepEqual(rows.map((r) => r.parts[0]!.share), [1, 0.5]);
  assert.match(rows[0]!.label, /^2 s · /);
});

test("a command's bar is cut in the key and the palette, on the scale of the greatest total", () => {
  const rows = usageCommandRows([{ id: "a", key: 3, palette: 2 }, { id: "b", key: 1, palette: 0 }], say);
  assert.deepEqual(rows[0]!.parts, [{ share: 0.6, tone: "accent" }, { share: 0.4, tone: "info" }]);
  assert.deepEqual(rows[1]!.parts.map((p) => p.share), [0.2, 0]);
  assert.match(rows[0]!.label, /command 5 3 2/);
});

test("a surface is a bar of 100 % cut at the abandon rate the server gave", () => {
  const [row] = usageSurfaceRows([{ surface: "card-handler", drafts: 2, active_ms: 0, abandoned: 1, abandoned_pct: 50, asked: 0, accepted: 0, files: 0 }], say);
  assert.deepEqual(row!.parts, [{ share: 0.5, tone: "accent" }, { share: 0.5, tone: "warn" }]);
  assert.match(row!.label, /surface 1 1 50/);
});

test("the context is segments of 100 %, each labelled with its word and count", () => {
  const row = usageSplit("Largeur", [{ value: "wide", n: 2 }, { value: "narrow", n: 2 }]);
  assert.deepEqual(row.parts.map((p) => p.share), [0.5, 0.5]);
  assert.equal(row.label, "wide 2 · narrow 2");
});

test("the gauge says the median depth out of ten, or a dash when no visit gave one", () => {
  assert.equal(usageDepthLabel(9), "9/10");
  assert.equal(usageDepthLabel(4.5), "5/10");
  assert.equal(usageDepthLabel(null), "—");
});
