import { test } from "node:test";
import assert from "node:assert/strict";
import { railSqueezed, railSqueezedIn } from "./rail.ts";

test("a page folds its rail for room when its content would have less than it needs beside the rail's column", () => {
  assert.equal(railSqueezed(1136, 56, 922), true);    // 1440 px, the sidebar open: 736 px beside the rail for a board of 4 columns
  assert.equal(railSqueezed(1372, 56, 922), false);   // the sidebar folded: 972 px, room enough
  assert.equal(railSqueezed(800, 56, 0), false);      // a page that needs nothing never folds its rail by itself
});

test("539:C1 the fold for room counts the wide rail's column", () => {
  assert.equal(railSqueezed(1136, 56, 720, true), true);     // 1440 px, the sidebar open: 576 px beside the 480 px rail
  assert.equal(railSqueezed(1372, 56, 720, true), false);    // the sidebar folded: 812 px
  assert.equal(railSqueezed(1372, 56, 760, true), false);    // a road of 5 columns
  assert.equal(railSqueezed(1136, 56, 720), false);          // the 320 px rail: 736 px, as before
});

test("532 the room is guessed from the window and the sidebar's fold before any measure", () => {
  assert.equal(railSqueezedIn(1200, false, 1156), true);   // 5 columns, the sidebar open: 896 px of page, 496 beside the rail
  assert.equal(railSqueezedIn(1440, false, 1156), true);
  assert.equal(railSqueezedIn(1920, true, 700), false);    // the sidebar folded, 3 columns: room enough
  assert.equal(railSqueezedIn(1920, false, 0), false);     // nothing needed, never
  assert.equal(railSqueezedIn(900, false, 450), false);    // up to 900 px the sidebar is a drawer, not a column: 500 px beside the rail
  assert.equal(railSqueezedIn(0, false, 1156), null);      // the window is not known: no decision, the measure will make it
  assert.equal(railSqueezedIn(undefined, false, 1156), null);
});
