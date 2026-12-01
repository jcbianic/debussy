import { test } from "node:test";
import assert from "node:assert/strict";
import { cardFigureTargets } from "./cardFigures.ts";
import type { CardDetail } from "./cards.ts";
import { tongueOf } from "../../../../test/i18n.ts";

const FR = tongueOf("fr");
const EN = tongueOf("en");
type Gap = CardDetail["targets"][number];
const gap = (g: Partial<Gap>): Gap => ({ measure: "cost", state: "", state_label: "", value: 1, target: 2, over: false, delta: -1, ...g });

test("a target is a reading like the others: a hand-set bound, « cible ≤ x », in its range or out of it with the gap", () => {
  const [within, over] = cardFigureTargets([gap({}), gap({ value: 3.2, over: true, delta: 1.2 })], FR);
  assert.deepEqual([within!.state, within!.stateWord, within!.bounds, within!.figure], ["in", "dans la cible", "cible ≤ $2.00", "$1.00"]);
  assert.deepEqual([over!.state, over!.outWord, over!.out], ["out", "hors plage, +$1.20", true]);
  assert.equal(over!.aria, "Coût : $3.20 ; cible ≤ $2.00, hors plage, +$1.20");
});

test("a lead and a stay are times; the stay names its state; the words follow the tongue", () => {
  const rows = cardFigureTargets([gap({ measure: "lead", value: 7200, target: 3600, over: true, delta: 3600 }), gap({ measure: "stay", state: "doing", state_label: "En cours", value: 60, target: 120 })], EN);
  assert.deepEqual(rows.map((r) => [r.key, r.label, r.figure, r.bounds]), [["lead:", "Lead time", "2 h 00", "target ≤ 1 h 00"], ["stay:doing", "Stay · En cours", "1 min", "target ≤ 2 min"]]);
  assert.equal(rows[0]!.outWord, "out of range, +1 h 00");
});

test("the console takes the brick's word: a value above its target that the brick does not say over is in", () => {
  const [r] = cardFigureTargets([gap({ value: 99, target: 2, over: false, delta: 97 })], FR);
  assert.equal(r!.state, "in");
});
