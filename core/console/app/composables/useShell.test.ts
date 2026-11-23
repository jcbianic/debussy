import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { sidebarFolded, sidebarToggle } from "./useShell.ts";

const sidebar = (collapsed: boolean, squeezed: boolean) => ({ collapsed: ref(collapsed), squeezed: ref(squeezed) });

test("the sidebar is drawn folded by the Director's choice, or for the page's room", () => {
  assert.equal(sidebarFolded(sidebar(false, false)), false);
  assert.equal(sidebarFolded(sidebar(true, false)), true);
  assert.equal(sidebarFolded(sidebar(false, true)), true);
});

test("the button unfolds a sidebar folded for room without remembering anything: the choice stays unfolded", () => {
  const s = sidebar(false, true);
  sidebarToggle(s);
  assert.equal(sidebarFolded(s), false);
  assert.equal(s.collapsed.value, false);
  assert.equal(s.squeezed.value, false);
});

test("the button unfolds a sidebar the Director folded, and folds an open one: that is remembered", () => {
  const s = sidebar(true, false);
  sidebarToggle(s);
  assert.deepEqual([s.collapsed.value, s.squeezed.value], [false, false]);
  sidebarToggle(s);
  assert.deepEqual([s.collapsed.value, s.squeezed.value], [true, false]);
});
