import { test } from "node:test";
import assert from "node:assert/strict";
import { railShow, railSqueezed } from "./rail.ts";

test("a page folds its rail for room when its content would have less than it needs beside the rail's column", () => {
  assert.equal(railSqueezed(1136, 56, 922), true);    // 1440 px, the sidebar open: 736 px beside the rail for a board of 4 columns
  assert.equal(railSqueezed(1372, 56, 922), false);   // the sidebar folded: 972 px, room enough
  assert.equal(railSqueezed(800, 56, 0), false);      // a page that needs nothing never folds its rail by itself
});

test("459 a page's request to show a section: a panel under 1100 px, the popover of a folded rail, the section itself in an unfolded one, nothing for a name the rail does not hold", () => {
  assert.equal(railShow({ narrow: true, folded: true }, true), "panel", "narrow wins: the rail is a panel, folded or not");
  assert.equal(railShow({ narrow: false, folded: true }, true), "peek");
  assert.equal(railShow({ narrow: false, folded: false }, true), "open");
  for (const state of [{ narrow: true, folded: false }, { narrow: false, folded: true }]) assert.equal(railShow(state, false), "none");
});
