import { test } from "node:test";
import assert from "node:assert/strict";
import { lineDiff } from "./agentInstructions.ts";

test("the lines two texts do not share are told as a diff: removed first, added after, the rest as context", () => {
  assert.deepEqual(lineDiff("a\nb\nc", "a\nB\nc"), [" a", "-b", "+B", " c"]);
  assert.deepEqual(lineDiff("a", "a"), [" a"]);
  assert.deepEqual(lineDiff("", "x\ny"), ["+x", "+y"]);
  assert.deepEqual(lineDiff("x\ny", ""), ["-x", "-y"]);
  assert.deepEqual(lineDiff("a\nb", "b\nc"), ["-a", " b", "+c"]);
});
