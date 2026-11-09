import { test } from "node:test";
import assert from "node:assert/strict";
import { changeTotals, contextShare, contextTone, splitPath } from "./insight.ts";

test("the context share is capped at one and zero when the window is unknown", () => {
  assert.equal(contextShare({ used: 50_000, window: 200_000, model: "" }), 0.25);
  assert.equal(contextShare({ used: 300_000, window: 200_000, model: "" }), 1);
  assert.equal(contextShare({ used: 10, window: 0, model: "" }), 0);
});

test("the context tone warns from 70 % and alarms from 85 %", () => {
  assert.equal(contextTone(0.69), "ok");
  assert.equal(contextTone(0.7), "warn");
  assert.equal(contextTone(0.849), "warn");
  assert.equal(contextTone(0.85), "bad");
});

test("the changes add up in files, lines added and lines removed", () => {
  const c = (added: number, removed: number) => ({ path: "/w/a", kind: "edit" as const, added, removed, run: 1, diff: [] });
  assert.deepEqual(changeTotals([c(3, 1), c(2, 0)]), { files: 2, added: 5, removed: 1 });
  assert.deepEqual(changeTotals([]), { files: 0, added: 0, removed: 0 });
});

test("a path splits into its name and its folder", () => {
  assert.deepEqual(splitPath("/w/core/a.py"), { name: "a.py", dir: "/w/core" });
  assert.deepEqual(splitPath("a.py"), { name: "a.py", dir: "" });
});
