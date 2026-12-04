import { test } from "node:test";
import assert from "node:assert/strict";
import { codePoints, textSize } from "./verbatim.ts";
import { tongueOf } from "../../../../test/i18n.ts";

test("a size is written in characters, from a thousand in k, in the reader's language", () => {
  assert.equal(textSize(412, tongueOf("fr")), "412 car.");
  assert.equal(textSize(4812, tongueOf("fr")), "4,8 k car.");
  assert.equal(textSize(4812, tongueOf("en")), "4.8 k chars");
  assert.equal(textSize(7412, tongueOf("en")), "7.4 k chars");
});

test("an extract is counted in code points, as the brick counts it, not in UTF-16 units", () => {
  const text = "😀".repeat(2010);
  assert.equal(text.length, 4020);
  assert.equal(codePoints(text), 2010);
  assert.equal(codePoints("abc"), 3);
});
