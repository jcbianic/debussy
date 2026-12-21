import { test } from "node:test";
import assert from "node:assert/strict";
import { railSqueezed, railSqueezedIn } from "./rail.ts";

test("a page folds its rail for room when its content would have less than it needs beside the rail's column", () => {
  assert.equal(railSqueezed(1136, 56, 922), true);
  assert.equal(railSqueezed(1372, 56, 922), false);
  assert.equal(railSqueezed(800, 56, 0), false);
});

test("539:C1 the fold for room counts the wide rail's column", () => {
  assert.equal(railSqueezed(1136, 56, 720, true), true);
  assert.equal(railSqueezed(1372, 56, 720, true), false);
  assert.equal(railSqueezed(1372, 56, 760, true), false);
  assert.equal(railSqueezed(1136, 56, 720), false);
});

test("532 the room is guessed from the window and the sidebar's fold before any measure", () => {
  assert.equal(railSqueezedIn(1200, false, 1156), true);
  assert.equal(railSqueezedIn(1440, false, 1156), true);
  assert.equal(railSqueezedIn(1920, true, 700), false);
  assert.equal(railSqueezedIn(1920, false, 0), false);
  assert.equal(railSqueezedIn(900, false, 450), false);
  assert.equal(railSqueezedIn(0, false, 1156), null);
  assert.equal(railSqueezedIn(undefined, false, 1156), null);
});
