import { test, afterEach } from "node:test";
import assert from "node:assert/strict";
import { moveMs } from "./move.ts";

afterEach(() => document.documentElement.style.removeProperty("--sk-move"));

test("with no token the move lasts no time", () => {
  assert.equal(moveMs(), 0);
});

test("the token's duration is read from the root, in milliseconds", () => {
  document.documentElement.style.setProperty("--sk-move", "220ms");
  assert.equal(moveMs(), 220);
  document.documentElement.style.setProperty("--sk-move", "0.3s");
  assert.equal(moveMs(), 300);
});
