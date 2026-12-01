import { test } from "node:test";
import assert from "node:assert/strict";
import { usualBounds, usualDomain, usualInsufficient, usualRangeWords } from "./usualRange.ts";
import { tongueOf } from "../../test/i18n.ts";

const FR = tongueOf("fr");
const EN = tongueOf("en");
const show = (v: number) => String(v);

test("a domain from 49 000 to 49 400 climbs over most of the height, from 49 000 and not 0", () => {
  const values = Array.from({ length: 10 }, (_, i) => 49_000 + i * (400 / 9));
  const { min, max } = usualDomain(values, { low: null, high: null });
  assert.ok(Math.abs(min - 49_000) < 50, `min ${min}`);
  assert.ok((values.at(-1)! - values[0]!) / (max - min) > 0.5);
});

test("a band [80, 90] and a point at 5: the band keeps a quarter of the height at least", () => {
  const { min, max } = usualDomain([82, 85, 88, 5], { low: 80, high: 90 });
  assert.ok((90 - 80) / (max - min) >= 0.25);
  assert.ok(5 < min, "the farthest value lies beyond the domain, at the chart's edge");
});

test("a flat domain is widened, and a band [0, 0] over zeros gives no NaN", () => {
  const flat = usualDomain([3, 3], { low: null, high: null });
  assert.ok(flat.max > flat.min);
  const zero = usualDomain([0, 0], { low: 0, high: 0 });
  assert.ok(zero.max > zero.min && Number.isFinite(zero.min) && Number.isFinite(zero.max));
});

test("the bounds say between, at least or at most, in each language alike", () => {
  assert.equal(usualBounds({ low: 80, high: 90 }, show, FR), "80 – 90");
  assert.equal(usualBounds({ low: 80, high: null }, show, FR), "≥ 80");
  assert.equal(usualBounds({ low: null, high: 90 }, show, EN), "≤ 90");
  assert.equal(usualBounds({ low: null, high: null }, show, EN), "");
});

test("the words of a range carry the count it was learned from, and say no more when none", () => {
  assert.equal(usualRangeWords("80 – 90 %", 14, FR), "plage habituelle 80 – 90 % (n 14)");
  assert.equal(usualRangeWords("80 – 90 %", 14, EN), "usual range 80 – 90 % (n 14)");
  assert.equal(usualRangeWords("80 – 90 %", 0, FR), "80 – 90 %");
});

test("too little history says how much there is and how much is needed", () => {
  assert.equal(usualInsufficient(5, 8, FR), "histoire insuffisante (5/8)");
  assert.equal(usualInsufficient(5, 8, EN), "insufficient history (5/8)");
});
