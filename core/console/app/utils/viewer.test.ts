import { test } from "node:test";
import assert from "node:assert/strict";
import { viewerStepped, viewerZoomed } from "./viewer.ts";

test("the zoom steps up and down (down to 25 %), holds at its ends and goes back to 100 %", () => {
  assert.deepEqual([viewerZoomed(100, -1), viewerZoomed(100, 1), viewerZoomed(25, -1), viewerZoomed(400, 1), viewerZoomed(300, 0), viewerZoomed(25, 0)], [75, 150, 25, 400, 100, 100]);
});

test("stepping goes round the images", () => {
  assert.deepEqual([viewerStepped(0, -1, 3), viewerStepped(2, 1, 3), viewerStepped(1, 1, 3)], [2, 0, 2]);
});
