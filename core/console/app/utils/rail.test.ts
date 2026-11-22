import { test } from "node:test";
import assert from "node:assert/strict";
import { railSqueezed } from "./rail.ts";

test("a page folds its rail for room when its content would have less than it needs beside the rail's column", () => {
  assert.equal(railSqueezed(1136, 56, 922), true);    // 1440 px, the sidebar open: 736 px beside the rail for a board of 4 columns
  assert.equal(railSqueezed(1372, 56, 922), false);   // the sidebar folded: 972 px, room enough
  assert.equal(railSqueezed(800, 56, 0), false);      // a page that needs nothing never folds its rail by itself
});
