import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { CardDetail } from "../../utils/cards.ts";
import RailTargets from "./RailTargets.vue";

const gap = (g: Partial<CardDetail["targets"][number]>): CardDetail["targets"][number] => ({ measure: "cost", state: "", state_label: "", value: 3.2, target: 2, over: true, delta: 1.2, kind: "target", status: "out", low: null, high: 2, n: 0, side: "high", out: true, source: "target", ...g });
const lines = (items: Element[]) => items.map((li) => [li.querySelector("b")!.textContent, li.querySelector("[data-test=rail-target-gap]")!.textContent, li.querySelector("[data-test=rail-target-figures]")!.textContent]);

test("a row per target that applies, on two lines: its label and signed gap above, its value / target below; the one over is marked", async () => {
  const { find, findAll } = await mount(RailTargets, { targets: [gap({}), gap({ measure: "lead", value: 600, target: 900, over: false, delta: -300 }), gap({ measure: "stay", state: "landing", state_label: "Atterrissage", value: 1200, target: 900, delta: 300 })] });
  assert.equal(find("table"), null);   // no column to cut at the rail's width
  const rows = findAll("[data-test=rail-targets] li");
  assert.deepEqual(lines(rows), [["Coût", "+$1.20", "$3.20 / $2.00"], ["Délai", "dans la cible", "10 min / 15 min"], ["Séjour · Atterrissage", "+5 min", "20 min / 15 min"]]);
  assert.deepEqual(rows.map((r) => r.hasAttribute("data-miss")), [true, false, true]);
  assert.deepEqual(rows.map((r) => r.querySelector("[data-icon=i-lucide-target]") !== null), [true, false, true]);   // never colour alone
});

test("with every target met, no row is marked", async () => {
  const { find } = await mount(RailTargets, { targets: [gap({ over: false, delta: -1 })] });
  assert.equal(find("[data-miss]"), null);
});
