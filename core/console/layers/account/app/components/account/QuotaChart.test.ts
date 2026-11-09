import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import QuotaChart from "./QuotaChart.vue";
import type { AccountQuotaHistory } from "../../utils/account.ts";

const point = (at: string, used: number, restarted = false) => ({ at, used, restarted });
const day: AccountQuotaHistory = {
  period: "24h", step: 300, start: "2026-11-08T12:00:00Z", end: "2026-11-09T12:00:00Z", since: "2026-11-09T08:00:00Z",
  series: [
    { kind: "five_hour", points: [point("2026-11-09T08:00:00Z", 0.2), point("2026-11-09T09:00:00Z", 0.6), point("2026-11-09T11:00:00Z", 0.1, true)] },
    { kind: "seven_day", points: [point("2026-11-09T08:00:00Z", 0.4), point("2026-11-09T11:00:00Z", 0.45)] },
  ],
};

test("a line per window, broken where it started again, and its legend", async () => {
  const { find, findAll } = await mount(QuotaChart, { history: day, modelValue: "24h" });
  assert.equal(findAll("[data-series=five_hour] polyline").length, 1);
  assert.equal(findAll("[data-series=five_hour] circle").length, 1);
  assert.equal(findAll("[data-series=seven_day] polyline").length, 1);
  assert.deepEqual(findAll(".line-chart__legend li").map((li) => li.textContent), ["5 heures", "7 jours", "de 0 à 100 % utilisé"]);
  assert.match(find("[data-test=quota-history-status]")!.textContent!, /toutes les 5 min/);
});

test("the period is chosen above the chart, and an empty history draws no chart", async () => {
  const { find, findAll, emitted } = await mount(QuotaChart, { history: { ...day, series: [], since: null }, modelValue: "24h" });
  assert.equal(find("svg"), null);
  assert.match(find("[data-test=quota-history-status]")!.textContent!, /^Pas encore de relevé/);
  const month = findAll(".segmented button").find((b) => b.textContent === "30 j") as HTMLButtonElement;
  month.click();
  assert.deepEqual(emitted["update:modelValue"], [["30d"]]);
});
