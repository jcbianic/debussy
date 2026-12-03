// A server's calls by day: 30 stacked bars (✓ under ✕), a tooltip a day, a dashed line where the per-tool detail starts, and a name for a screen reader.
import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Days from "./ConnectorDays.vue";

const days = Array.from({ length: 30 }, (_, i) => ({ day: `2026-11-${String(i + 1).padStart(2, "0")}`, ok: i === 2 ? 6 : 0, ko: i === 2 ? 2 : 0 }));
const now = Date.parse("2026-11-30T10:00:00Z");

test("it draws one bar a day, the successes under the failures, as tall as the day's share of the busiest", async () => {
  const { findAll } = await mount(Days, { days, since: "", now });
  const bars = findAll("[data-test=day]") as HTMLElement[];
  assert.equal(bars.length, 30);
  assert.equal(bars[2]!.style.getPropertyValue("--sk-ok"), "0.75");
  assert.equal(bars[2]!.style.getPropertyValue("--sk-ko"), "0.25");
  assert.equal(bars[0]!.style.getPropertyValue("--sk-ok"), "0");
});

test("a day's tooltip says its date, its successes and its failures", async () => {
  const { findAll } = await mount(Days, { days, since: "", now });
  assert.match(findAll("[data-test=day]")[2]!.getAttribute("title")!, /3 novembre.*6 ✓ · 2 ✕/);
});

test("the dashed line stands at the day the detail starts, and nowhere without one", async () => {
  const { findAll, set } = await mount(Days, { days, since: "2026-11-18T09:00:00Z", now });
  assert.deepEqual(findAll("[data-test=day]").flatMap((b, i) => (b.hasAttribute("data-since") ? [i] : [])), [17]);
  await set({ since: "" });
  assert.equal(findAll("[data-since]").length, 0);
});

test("the plot is named for a screen reader and the legend has icons, not colours alone", async () => {
  const { find } = await mount(Days, { days, since: "", now });
  assert.match(find("[role=img]")!.getAttribute("aria-label")!, /30 jours.*6 ✓.*2 ✕/);
  assert.match(find("[data-test=days-legend]")!.textContent!, /réussis.*échecs/);
});

test("the line and the days are read in the zone the brick cut them in (UTC), not the reader's: just before midnight it stays on its day", async () => {
  const { findAll } = await mount(Days, { days, since: "2026-11-17T23:30:00Z", now });   // the tests run in Paris, where it is already the 18th
  assert.deepEqual(findAll("[data-test=day]").flatMap((b, i) => (b.hasAttribute("data-since") ? [i] : [])), [16]);
});

test("the axis names the first, the middle and the last day", async () => {
  const { findAll } = await mount(Days, { days, since: "", now });
  assert.deepEqual(findAll("[data-test=days-axis] span").map((s) => s.textContent), ["dimanche 1 novembre", "dimanche 15 novembre", "Aujourd'hui"]);
});
