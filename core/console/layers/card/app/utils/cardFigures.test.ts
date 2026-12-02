import { test } from "node:test";
import assert from "node:assert/strict";
import { cardFigureSignal, cardFigureTargets } from "./cardFigures.ts";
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

const sig = (s: Partial<CardDetail["signal"]> = {}): CardDetail["signal"] => ({ out: 0, of: 0, others: 0, outside: false, unranged: 0, n: 0, need: 8, ...s });

test("the signal tells the brick's count and the figures it was counted among, and nothing else", () => {
  assert.equal(cardFigureSignal(sig({ out: 3, of: 11 }), FR)!.text, "3 hors plage, sur 11 chiffres de la carte");
  assert.equal(cardFigureSignal(sig({ out: 1, of: 11 }), FR)!.text, "1 hors plage, sur 11 chiffres de la carte");
  assert.equal(cardFigureSignal(sig({ out: 0, of: 11 }), FR)!.text, "Aucun hors plage, sur 11 chiffres de la carte");
  assert.equal(cardFigureSignal(sig({ out: 3, of: 11 }), EN)!.text, "3 out of range, among 11 figures of the card");
});

test("the signal draws the attention tone only when the brick counts one out", () => {
  assert.equal(cardFigureSignal(sig({ out: 2, of: 5, outside: true }), FR)!.attention, true);
  assert.equal(cardFigureSignal(sig({ out: 0, of: 5 }), FR)!.attention, false);
});

test("contradiction: the brick says 5, whatever the readings below say, and the screen says 5", () => {
  assert.match(cardFigureSignal(sig({ out: 5, of: 11 }), FR)!.text, /^5 hors plage/);
});

test("figures without a range yet are said with the fewest values behind one and what a range asks; none tracked: no signal", () => {
  assert.equal(cardFigureSignal(sig({ out: 0, of: 11, unranged: 2, n: 5, need: 8 }), FR)!.unranged, "2 sans plage, histoire insuffisante (5/8)");
  assert.equal(cardFigureSignal(sig({ out: 0, of: 11 }), FR)!.unranged, "");
  assert.equal(cardFigureSignal(sig(), FR), null);
});
