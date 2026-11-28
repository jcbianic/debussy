import { test } from "node:test";
import assert from "node:assert/strict";
import { boardDrain, boardDrainText, type BoardDrain } from "./boardDrain.ts";
import { tongueOf } from "../../../../test/i18n.ts";

const FR = tongueOf("fr");
const EN = tongueOf("en");
const H = 3600;
const drain = (over: Partial<BoardDrain> = {}): BoardDrain => ({
  column: "build", cards: 12, exits: 9, places: 2, median: 3 * H, seconds: 18 * H, ...over,
});

test("a drain is said in hours: « ≈ 18 h », « < 1 h » under an hour, « 0 h » for no card, « — » when unknown", () => {
  assert.equal(boardDrainText(drain(), FR), "≈ 18 h");
  assert.equal(boardDrainText(drain({ seconds: 17.6 * H }), FR), "≈ 18 h");
  assert.equal(boardDrainText(drain({ seconds: H - 1 }), FR), "< 1 h");
  assert.equal(boardDrainText(drain({ seconds: 0 }), FR), "< 1 h"); // cards are there, and nothing was worked: not « 0 h »
  assert.equal(boardDrainText(drain({ cards: 0, seconds: 0 }), FR), "0 h");
  assert.equal(boardDrainText(drain({ seconds: null }), FR), "—");
});

test("a drain is always said in hours, rounded to the hour, whatever its size", () => {
  assert.equal(boardDrainText(drain({ seconds: 47 * H }), FR), "≈ 47 h");
  assert.equal(boardDrainText(drain({ seconds: 47.6 * H }), FR), "≈ 48 h");
  assert.equal(boardDrainText(drain({ seconds: 48 * H }), FR), "≈ 48 h");
  assert.equal(boardDrainText(drain({ seconds: 312 * H }), FR), "≈ 312 h");
});

test("in English the unit is the hour, whatever the size", () => {
  assert.equal(boardDrainText(drain(), EN), "≈ 18 h");
  assert.equal(boardDrainText(drain({ seconds: 50 * H }), EN), "≈ 50 h");
  assert.equal(boardDrainText(drain({ seconds: 312 * H }), EN), "≈ 312 h");
  assert.equal(boardDrainText(drain({ seconds: 100 }), EN), "< 1 h");
});

test("the tip says the cards, the places and the median over the exits, and that it is the work alone", () => {
  const d = boardDrain(drain(), FR);
  assert.equal(d.value, "≈ 18 h");
  assert.equal(d.unknown, false);
  assert.equal(d.head, "Vidage ≈ 18 h");
  assert.equal(d.body, "12 cartes · 2 places · 3 h par carte (médiane de 9 sorties sur 30 j)");
  assert.equal(d.note, "Temps de travail seul : sans l'attente du Directeur, les arrivées ni les retours. Le calendrier sera plus long.");
  assert.equal(d.label, `${d.head} : ${d.body}. ${d.note}`);
});

test("one card and one place are singular; a median under an hour says « < 1 h »", () => {
  const d = boardDrain(drain({ cards: 1, places: 1, median: 600, seconds: 600 }), FR);
  assert.equal(d.body, "1 carte · 1 place · < 1 h par carte (médiane de 9 sorties sur 30 j)");
});

test("an empty column says its cards and exits, no places and no median, and has no caveat", () => {
  const d = boardDrain(drain({ cards: 0, exits: 3, places: 0, median: null, seconds: 0 }), FR);
  assert.equal(d.value, "0 h");
  assert.equal(d.note, "");
  assert.equal(d.body, "0 carte · 3 sorties sur 30 j");
});

test("unknown: « — », flagged, no caveat, and the 5 exits it takes at least", () => {
  const d = boardDrain(drain({ exits: 3, median: null, seconds: null }), FR);
  assert.equal(d.value, "—");
  assert.equal(d.unknown, true);
  assert.equal(d.head, "Vidage non estimé");
  assert.match(d.body, /3 sorties sur 30 j/);
  assert.match(d.body, /5 sorties au moins/);
  assert.equal(d.note, "");
  assert.match(d.label, /5 sorties au moins/);
});
