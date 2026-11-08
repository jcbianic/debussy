import { test } from "node:test";
import assert from "node:assert/strict";
import { pageBounds, pageWindow } from "./page.ts";

test("a page of a list says where it starts and ends, and how many pages there are", () => {
  assert.deepEqual(pageBounds(87, 1, 10), { page: 1, pages: 9, offset: 0, from: 1, to: 10 });
  assert.deepEqual(pageBounds(87, 9, 10), { page: 9, pages: 9, offset: 80, from: 81, to: 87 });
  assert.deepEqual(pageBounds(20, 2, 10), { page: 2, pages: 2, offset: 10, from: 11, to: 20 });
});

test("a page out of range is brought back into it; an empty list has one empty page", () => {
  assert.equal(pageBounds(87, 99, 10).page, 9);
  assert.equal(pageBounds(87, 0, 10).page, 1);
  assert.deepEqual(pageBounds(0, 1, 10), { page: 1, pages: 1, offset: 0, from: 0, to: 0 });
});

test("the page numbers shown keep the first, the last and the neighbours of the current one, with gaps as ellipses", () => {
  assert.deepEqual(pageWindow(1, 3), [1, 2, 3]);
  assert.deepEqual(pageWindow(1, 9), [1, 2, "…", 9]);
  assert.deepEqual(pageWindow(5, 9), [1, "…", 4, 5, 6, "…", 9]);
  assert.deepEqual(pageWindow(9, 9), [1, "…", 8, 9]);
  assert.deepEqual(pageWindow(3, 5), [1, 2, 3, 4, 5]);
  assert.deepEqual(pageWindow(1, 1), [1]);
});
