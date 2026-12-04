import { test } from "node:test";
import assert from "node:assert/strict";
import { blockSize, inputParts, shownOf, textSize } from "./verbatim.ts";
import { tongueOf } from "../../../../test/i18n.ts";

test("a size is written in characters, from a thousand in k, in the reader's language", () => {
  assert.equal(textSize(412, tongueOf("fr")), "412 car.");
  assert.equal(textSize(4812, tongueOf("fr")), "4,8 k car.");
  assert.equal(textSize(4812, tongueOf("en")), "4.8 k chars");
  assert.equal(textSize(7412, tongueOf("en")), "7.4 k chars");
});

test("an extract is counted in code points, as the brick counts it, not in UTF-16 units", () => {
  const text = "😀".repeat(2000);
  assert.equal(text.length, 4000);
  assert.equal(shownOf(text, 2010, tongueOf("en")), "cut here · 2,000 of 2,010 chars");
});

test("an input is told as short pairs, then as blocks for what is long (over 80 characters, or on several lines), in the input's order", () => {
  const input = { file_path: "a.py", content: "x".repeat(81), mode: "w", note: "a\nb", limit: 3 };
  const { pairs, blocks } = inputParts(input);
  assert.deepEqual(pairs, [["file_path", "a.py"], ["mode", "w"], ["limit", "3"]]);
  assert.deepEqual(blocks.map(([k]) => k), ["content", "note"]);
  assert.equal(inputParts({ a: "x".repeat(80) }).blocks.length, 0);
});

test("a value that is not a string is written as its JSON, and lines are counted in the size of a block", () => {
  assert.deepEqual(inputParts({ edits: [{ a: 1 }] }).pairs, [["edits", "[{\"a\":1}]"]]);
  assert.equal(blockSize("a\nb\nc", tongueOf("fr")), "3 lignes · 5 car.");
  assert.equal(blockSize("a", tongueOf("en")), "1 line · 1 chars");
});
