import { test } from "node:test";
import assert from "node:assert/strict";
import { diffKind } from "./diff.ts";

test("a diff line is an addition, a removal, a hunk header or context", () => {
  assert.deepEqual(["+a", "-b", "@@ x", " c"].map(diffKind), ["add", "del", "hunk", "ctx"]);
});
