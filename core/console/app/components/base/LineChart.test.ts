import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import LineChart from "./LineChart.vue";

const base = { start: "2026-11-01T00:00:00Z", end: "2026-11-03T00:00:00Z", unit: "%", label: "Sessions" };
const piece = (...v: number[]) => v.map((value, i) => ({ t: Date.parse(base.start) + i * 86_400_000, v: value }));
const series = (...pieces: ReturnType<typeof piece>[]) => [{ key: "a", label: "A", pieces }];
const cy = (el: Element) => Number(el.getAttribute("cy"));

test("without min nor band the scale is 0 to max, as the host and the quota draw it", async () => {
  const { findAll, find } = await mount(LineChart, { ...base, series: series(piece(0, 50, 100)) });
  const points = find("polyline")!.getAttribute("points")!.split(" ").map((p) => Number(p.split(",")[1]));
  assert.deepEqual(points, [154, 80, 6]);
  assert.equal(findAll(".line-chart__band").length, 0);
  assert.equal(findAll(".line-chart__edge").length, 0);
});

test("with min a point rests on min, not on 0", async () => {
  const { find } = await mount(LineChart, { ...base, min: 49_000, max: 49_400, grid: [49_000, 49_400], series: series(piece(49_000, 49_400)) });
  assert.deepEqual(find("polyline")!.getAttribute("points")!.split(" ").map((p) => Number(p.split(",")[1])), [154, 6]);
});

test("the band is drawn between low and high, under the lines", async () => {
  const { find } = await mount(LineChart, { ...base, min: 0, max: 100, series: series(piece(10, 20)), band: { low: 25, high: 75 } });
  const band = find(".line-chart__band")!;
  assert.equal(Number(band.getAttribute("y")), 43);
  assert.equal(Number(band.getAttribute("height")), 74);
  const order = [...find("svg")!.children].map((c) => c.getAttribute("class") ?? c.tagName);
  assert.ok(order.findIndex((c) => c.includes("band")) < order.findIndex((c) => c === "g"));
});

test("a band whose low is its high is drawn as a thin line, not dropped", async () => {
  const { find } = await mount(LineChart, { ...base, min: 0, max: 100, series: series(piece(10, 20)), band: { low: 50, high: 50 } });
  assert.ok(Number(find(".line-chart__band")!.getAttribute("height")) > 0);
});

test("a point with an id is focusable, says its label as a title and emits pick on click and on Enter", async () => {
  const pts = [{ t: Date.parse(base.start), v: 10, id: 238, label: "#238 · 10" }, { t: Date.parse(base.end), v: 20, id: 239, label: "#239 · 20" }];
  const { findAll, emitted } = await mount(LineChart, { ...base, series: series(pts) });
  const dots = findAll(".line-chart__point");
  assert.equal(dots.length, 2);
  assert.equal(dots[0]!.getAttribute("tabindex"), "0");
  assert.equal(dots[0]!.querySelector("title")!.textContent, "#238 · 10");
  (dots[0] as SVGElement).dispatchEvent(new MouseEvent("click", { bubbles: true }));
  dots[1]!.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", bubbles: true }));
  assert.deepEqual(emitted.pick, [[238], [239]]);
});

test("a point beyond the domain rests at the edge and is marked", async () => {
  const pts = [{ t: Date.parse(base.start), v: 5, id: 1, label: "#1 · 5" }, { t: Date.parse(base.end), v: 85, id: 2, label: "#2 · 85" }];
  const { findAll } = await mount(LineChart, { ...base, min: 80, max: 90, series: series(pts) });
  assert.equal(cy(findAll(".line-chart__point")[0]!), 154);
  assert.equal(findAll(".line-chart__edge").length, 1);
});

test("a hollow point is an empty circle, off the line", async () => {
  const pts = [{ t: Date.parse(base.start), v: 10, id: 1 }, { t: Date.parse(base.start) + 43_200_000, v: 12, id: 2, hollow: true }, { t: Date.parse(base.end), v: 14, id: 3 }];
  const { findAll, find } = await mount(LineChart, { ...base, series: series(pts) });
  assert.equal(findAll(".line-chart__point--hollow").length, 1);
  assert.equal(find("polyline")!.getAttribute("points")!.split(" ").length, 2);
});

test("the vertical axis is labelled at its bottom, its middle and its top: 0, 50 and 100 % for shares, else in the chart's own words", async () => {
  const ticks = async (more = {}) => (await mount(LineChart, { ...base, series: series(piece(10, 20)), ...more })).findAll("[data-test=chart-ticks] span").map((s) => s.textContent);
  assert.deepEqual(await ticks(), ["100 %", "50 %", "0"]);
  assert.deepEqual(await ticks({ min: 0, max: 4 }), ["4", "2", "0"]);
  assert.deepEqual(await ticks({ min: 0, max: 1, tick: (v: number) => `${v} $` }), ["1 $", "0.5 $", "0 $"]);
});
