import { test } from "node:test";
import assert from "node:assert/strict";
import { agentDiffLines } from "./agentInstructions.ts";

test("the lines two texts do not share are told as a diff: removed first, added after, the rest as context", () => {
  assert.deepEqual(agentDiffLines("a\nb\nc", "a\nB\nc"), [" a", "-b", "+B", " c"]);
  assert.deepEqual(agentDiffLines("a", "a"), [" a"]);
  assert.deepEqual(agentDiffLines("", "x\ny"), ["+x", "+y"]);
  assert.deepEqual(agentDiffLines("x\ny", ""), ["-x", "-y"]);
  assert.deepEqual(agentDiffLines("a\nb", "b\nc"), ["-a", " b", "+c"]);
});
