import { test } from "node:test";
import assert from "node:assert/strict";
import { cardRangeKept, cardRangeSignal, type CardRangeSignal } from "./cardRange.ts";
import type { CardMeasure } from "./cardMeasure.ts";
import { tongueOf } from "../../../../test/i18n.ts";

const FR = tongueOf("fr");
const EN = tongueOf("en");
const signal = (s: Partial<CardRangeSignal> = {}): CardRangeSignal => ({ out: 0, of: 0, unranged: 0, n: 0, need: 8, ...s });

test("with nothing out the signal says « Dans la plage », without the alert", () => {
  const s = cardRangeSignal(signal({ of: 5 }), FR);
  assert.deepEqual([s.out, s.head, s.sub, s.aria], [false, "Dans la plage", "sur 5 chiffres de la carte", "Dans la plage, sur 5 chiffres de la carte"]);
});

test("with some out it says « N hors plage » on top of « sur M chiffres de la carte »", () => {
  const s = cardRangeSignal(signal({ out: 2, of: 9 }), FR);
  assert.deepEqual([s.out, s.head, s.sub, s.aria], [true, "2 hors plage", "sur 9 chiffres de la carte", "2 hors plage, sur 9 chiffres de la carte"]);
});

test("a figure out says « 1 hors plage », and a card with no figure says nothing of its figures", () => {
  assert.equal(cardRangeSignal(signal({ out: 1, of: 1 }), FR).sub, "sur 1 chiffre de la carte");
  assert.equal(cardRangeSignal(signal(), FR).sub, "");
});

test("figures with no range yet are told with the values still missing, n out of need", () => {
  assert.equal(cardRangeSignal(signal({ of: 4, unranged: 2, n: 3 }), FR).unranged, "2 sans plage : histoire insuffisante (3/8)");
  assert.equal(cardRangeSignal(signal({ of: 4 }), FR).unranged, "");
});

test("it says the same in English", () => {
  const s = cardRangeSignal(signal({ out: 3, of: 8, unranged: 1, n: 2 }), EN);
  assert.deepEqual([s.head, s.sub, s.unranged], ["3 out of range", "of 8 figures of the card", "1 without a range: not enough history (2/8)"]);
  assert.equal(cardRangeSignal(signal({ of: 2 }), EN).head, "Within range");
});

const row = (metric: CardMeasure["rows"][number]["metric"], out: boolean): CardMeasure["rows"][number] => ({ metric, card: null, repo: null, files: [], head: 5, reads: "value", why: "", usual: null, out, delta: out ? 2 : 0, side: "high", source: "usual" });
const measure = (rows: CardMeasure["rows"]): CardMeasure => ({ at: "2026-11-30T13:06:12Z", commit: "3f2a1c4", dirty: false, suite: "fast", reference: 238, based: true, report: "none", rows });

test("the rail keeps the readings that are out and no other, by what the brick said", () => {
  const kept = cardRangeKept(measure([row("lines", true), row("coverage", false), row("debts", true)]), FR);
  assert.deepEqual(kept.map((m) => m.metric), ["lines", "debts"]);
  assert.deepEqual(cardRangeKept(null, FR), []);
});
