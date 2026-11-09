import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Chart from "./Chart.vue";
import type { HostHistoryView, HostPoint } from "../../utils/host.ts";

const point = (at: string, cpu: number | null, gap = false): HostPoint => ({ at, cpu, mem: 50, swap: null, disk: 90, gap });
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
