import { test } from "node:test";
import assert from "node:assert/strict";
import { readingAt } from "./reading.ts";

test("the target being read is the last one reached, the first while none is, the last at the end", () => {
  assert.equal(readingAt([true, true, false, false], false), 1);
  assert.equal(readingAt([true, false, true, false], false), 2, "the last reached, whatever is before it");
  assert.equal(readingAt([false, false, false], false), 0);
  assert.equal(readingAt([true, false, false], true), 2, "the end of the document is on screen");
  assert.equal(readingAt([], false), 0);
  assert.equal(readingAt([], true), 0);
});
