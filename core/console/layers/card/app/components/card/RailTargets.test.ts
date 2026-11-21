import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { CardDetail } from "../../utils/cards.ts";
import RailTargets from "./RailTargets.vue";

const gap = (g: Partial<CardDetail["targets"][number]>): CardDetail["targets"][number] => ({ measure: "cost", state: "", state_label: "", value: 3.2, target: 2, over: true, delta: 1.2, ...g });
const cells = (rows: Element[]) => rows.map((r) => [...r.querySelectorAll("td")].map((c) => c.textContent));

test("a row per target that applies: its value, its target, its signed gap or « dans la cible »; the one over is marked", async () => {
  const { find, findAll } = await mount(RailTargets, { targets: [gap({}), gap({ measure: "lead", value: 600, target: 900, over: false, delta: -300 }), gap({ measure: "stay", state: "landing", state_label: "Atterrissage", value: 1200, target: 900, delta: 300 })] });
  assert.deepEqual(findAll("th").map((h) => h.textContent), ["Mesure", "Valeur", "Cible", "Écart"]);
  const rows = findAll("[data-test=rail-targets] tbody tr");
  assert.deepEqual(cells(rows), [["Coût", "$3.20", "$2.00", "+$1.20"], ["Délai", "10 min", "15 min", "dans la cible"], ["Séjour · Atterrissage", "20 min", "15 min", "+5 min"]]);
  assert.deepEqual(rows.map((r) => r.hasAttribute("data-miss")), [true, false, true]);
  assert.ok(find("[data-test=rail-targets] [data-icon=i-lucide-target]"), "the miss carries the target icon, never colour alone");
});

test("with every target met, no row is marked", async () => {
  const { find } = await mount(RailTargets, { targets: [gap({ over: false, delta: -1 })] });
  assert.equal(find("[data-miss]"), null);
});
