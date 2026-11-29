// The fixture image of the demo walks is a real PNG, of the size asked.
import { test } from "node:test";
import assert from "node:assert/strict";
import { solid } from "./png.mjs";

test("solid is a PNG of the size asked", () => {
  const png = solid(40, 60, [1, 2, 3]);
  assert.deepEqual([...png.subarray(0, 8)], [137, 80, 78, 71, 13, 10, 26, 10]);
  assert.deepEqual([png.readUInt32BE(16), png.readUInt32BE(20)], [40, 60]);
});
