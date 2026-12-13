import { test } from "node:test";
import assert from "node:assert/strict";
import { cardMarginStack } from "./cardMargin.ts";

test("a lone note is level with its block", () => {
  assert.deepEqual(cardMarginStack([120], [40], 8), [120]);
});
test("the second of two close notes goes under the first, with the gap", () => {
  assert.deepEqual(cardMarginStack([100, 110], [50, 30], 8), [100, 158]);
});
test("notes that clear each other stay where their blocks are", () => {
  assert.deepEqual(cardMarginStack([0, 200], [40, 40], 8), [0, 200]);
});
test("the order is kept: a pushed note pushes the next", () => {
  assert.deepEqual(cardMarginStack([0, 10, 20], [30, 30, 30], 10), [0, 40, 80]);
});
test("no note, nothing", () => {
  assert.deepEqual(cardMarginStack([], [], 8), []);
});
