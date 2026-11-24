import { test } from "node:test";
import assert from "node:assert/strict";
import { pageBounds, pageParams, pageWindow, withPageParams } from "./page.ts";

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

test("the page and the size are read from the query, under a prefix, and a wrong value gives the default", () => {
  assert.deepEqual(pageParams({}), { page: 1, size: 50 });
  assert.equal(pageParams({ page: "0" }).page, 1);
  assert.equal(pageParams({ page: "abc" }).page, 1);
  assert.equal(pageParams({ page: "2.5" }).page, 1);
  assert.deepEqual(pageParams({ page: "4", size: "25" }), { page: 4, size: 25 });
  assert.equal(pageParams({ size: "30" }).size, 50);
  assert.deepEqual(pageParams({ given_page: "3", given_size: "100", page: "9" }, "given_"), { page: 3, size: 100 });
});

test("the page and the size are written in the query, the defaults left out and the other keys kept", () => {
  assert.deepEqual(withPageParams({ view: "x" }, { page: 3, size: 25 }), { view: "x", page: "3", size: "25" });
  assert.deepEqual(withPageParams({ view: "x", page: "3", size: "25" }, { page: 1, size: 50 }), { view: "x" });
  assert.deepEqual(withPageParams({ page: "2", given_page: "5" }, { page: 1, size: 25 }, "given_"), { page: "2", given_size: "25" });
});
