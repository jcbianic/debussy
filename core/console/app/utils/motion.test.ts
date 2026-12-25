import { test } from "node:test";
import assert from "node:assert/strict";
import { easeOut, glideStep } from "./motion.ts";

test("the ease leaves fast and lands slowly", () => {
  assert.deepEqual([easeOut(0), easeOut(0.5), easeOut(1)], [0, 0.875, 1]);
});

test("the glide closes on its target and says when it is done; a newcomer starts from what it is given", () => {
  const first = glideStep({ x: 0, r: 0 }, { x: 100, r: 20 }, 0.5);
  assert.deepEqual([first.next.x, first.busy], [50, true]);
  assert.deepEqual(glideStep({ x: 99.9, r: 19.9 }, { x: 100, r: 20 }, 0.5), { next: { x: 100, r: 20 }, busy: false });
  assert.deepEqual(glideStep({ x: 0 }, { x: 100 }, 1), { next: { x: 100 }, busy: false }, "under reduced motion it lands at once");
});
