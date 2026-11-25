import { test } from "node:test";
import assert from "node:assert/strict";
import { boardDrain, boardDrainText, type BoardDrain } from "./boardDrain.ts";
import { tongueOf } from "../../../../test/i18n.ts";

const FR = tongueOf("fr");
const EN = tongueOf("en");
const DAY = 86_400;
const drain = (over: Partial<BoardDrain> = {}): BoardDrain => ({ column: "build", cards: 12, exits: 30, seconds: 12 * DAY, ...over });

test("a drain is said in whole days: « ≈ 12 j », « < 1 j » under a day, « 0 j » for none, « — » when unknown", () => {
  assert.equal(boardDrainText(12 * DAY, FR), "≈ 12 j");
  assert.equal(boardDrainText(12.4 * DAY, FR), "≈ 12 j");
  assert.equal(boardDrainText(DAY - 1, FR), "< 1 j");
  assert.equal(boardDrainText(0, FR), "0 j");
  assert.equal(boardDrainText(null, FR), "—");
});

test("in English the unit is the day, « ≈ 12 d »", () => {
  assert.equal(boardDrainText(12 * DAY, EN), "≈ 12 d");
  assert.equal(boardDrainText(100, EN), "< 1 d");
});

test("the tip says the stock and the exits over 30 days, and that the estimate is optimistic", () => {
  const d = boardDrain(drain(), "Construction", FR);
  assert.equal(d.value, "≈ 12 j");
  assert.equal(d.unknown, false);
  assert.equal(d.head, "Vidage ≈ 12 j");
  assert.equal(d.body, "12 cartes dans Construction · 30 sorties sur 30 j.");
  assert.equal(d.note, "Ignore les arrivées et les retours : estimation optimiste.");
  assert.equal(d.label, `${d.head} : ${d.body} ${d.note}`);
});

test("under a day keeps the caveat; an empty column has none, even under 5 exits", () => {
  assert.equal(boardDrain(drain({ cards: 2, exits: 75, seconds: 3600 }), "Construction", FR).value, "< 1 j");
  assert.ok(boardDrain(drain({ cards: 2, exits: 75, seconds: 3600 }), "Construction", FR).note);
  const empty = boardDrain(drain({ cards: 0, exits: 3, seconds: 0 }), "Construction", FR);
  assert.equal(empty.value, "0 j");
  assert.equal(empty.note, "");
  assert.equal(empty.body, "0 carte dans Construction · 3 sorties sur 30 j.");
});

test("unknown: « — », flagged, no caveat, and the 5 exits it takes at least", () => {
  const d = boardDrain(drain({ exits: 3, seconds: null }), "Construction", FR);
  assert.equal(d.value, "—");
  assert.equal(d.unknown, true);
  assert.equal(d.head, "Vidage non estimé");
  assert.match(d.body, /3 sorties sur 30 j/);
  assert.match(d.body, /5 sorties au moins/);
  assert.equal(d.note, "");
  assert.match(d.label, /5 sorties au moins/);
});
