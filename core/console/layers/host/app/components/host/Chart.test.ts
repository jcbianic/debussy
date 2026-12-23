import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Chart from "./Chart.vue";
import type { HostHistoryView, HostPoint } from "../../utils/host.ts";

const point = (at: string, cpu: number | null, gap = false): HostPoint => ({ at, cpu, mem: 50, swap: null, disk: 90, cpu_c: null, nvme_c: null, pressure: null, gap });
const day: HostHistoryView = {
  period: "24h", step: 300, start: "2026-11-08T12:00:00Z", end: "2026-11-09T12:00:00Z", since: "2026-11-09T10:00:00Z",
  points: [point("2026-11-09T10:00:00Z", 20), point("2026-11-09T10:05:00Z", 30), point("2026-11-09T11:00:00Z", 40, true)],
};

test("a line per measure read, broken at a gap; a lone point is a dot", async () => {
  const { find, findAll } = await mount(Chart, { history: day, modelValue: "24h" });
  assert.equal(findAll("[data-series=cpu] polyline").length, 1);
  assert.equal(findAll("[data-series=cpu] circle").length, 1);
  assert.equal(findAll("[data-series=swap] polyline, [data-series=swap] circle").length, 0);
  assert.deepEqual(findAll(".line-chart__legend li").map((li) => li.textContent), ["CPU", "Mémoire", "Swap", "Disque", "de 0 à 100 % utilisé"]);
  assert.match(find("[data-test=host-history-status]")!.textContent!, /toutes les 5 min/);
});

test("the period is chosen above the chart, and an empty history draws no chart", async () => {
  const { find, findAll, emitted } = await mount(Chart, { history: { ...day, points: [], since: null }, modelValue: "24h" });
  assert.equal(find("svg"), null);
  const week = findAll(".segmented button").find((b) => b.textContent === "7 j") as HTMLButtonElement;
  week.click();
  assert.deepEqual(emitted["update:modelValue"], [["7d"]]);
});

test("the temperatures have a chart of their own in °C, the chart of shares untouched", async () => {
  const points = day.points.map((p, i) => ({ ...p, cpu_c: i === 1 ? null : 50 + i, nvme_c: 40 }));
  const { findAll } = await mount(Chart, { history: { ...day, points }, modelValue: "24h" });
  const [shares, heat] = findAll(".line-chart");
  assert.deepEqual([...shares!.querySelectorAll(".line-chart__legend li")].map((li) => li.textContent), ["CPU", "Mémoire", "Swap", "Disque", "de 0 à 100 % utilisé"]);
  assert.equal(shares!.querySelectorAll("[data-series=cpu_c]").length, 0);
  assert.deepEqual([...heat!.querySelectorAll(".line-chart__legend li")].map((li) => li.textContent), ["CPU", "NVMe", "en °C"]);
  assert.equal(heat!.querySelectorAll("[data-series=cpu_c] circle").length, 2);
  assert.equal(heat!.querySelectorAll("[data-series=nvme_c] polyline").length, 1);
});

test("a Mac's chart is its pressure from 0 to 4, and no temperature means no second chart", async () => {
  const points = day.points.map((p) => ({ ...p, pressure: 1 }));
  const mac = await mount(Chart, { history: { ...day, points }, modelValue: "24h" });
  assert.deepEqual([...mac.findAll(".line-chart")[1]!.querySelectorAll(".line-chart__legend li")].map((li) => li.textContent), ["Pression", "de 0 à 4"]);
  const none = await mount(Chart, { history: day, modelValue: "24h" });
  assert.equal(none.findAll(".line-chart").length, 1);
});

test("a click on an entry of the legend leaves its series alone, its silences kept; a second click brings the others back", async () => {
  const { find, findAll } = await mount(Chart, { history: day, modelValue: "24h" });
  const drawn = () => findAll("svg [data-series]").map((g) => g.getAttribute("data-series"));
  const cpu = find(".line-chart__legend [data-series=cpu] button") as HTMLButtonElement;
  assert.deepEqual(drawn(), ["cpu", "mem", "swap", "disk"]);
  cpu.click();
  await new Promise((r) => setTimeout(r));
  assert.deepEqual(drawn(), ["cpu"]);
  assert.equal(cpu.getAttribute("aria-pressed"), "true");
  assert.deepEqual([findAll("svg polyline").length, findAll("svg circle").length], [1, 1]);
  cpu.click();
  await new Promise((r) => setTimeout(r));
  assert.deepEqual(drawn(), ["cpu", "mem", "swap", "disk"]);
});
