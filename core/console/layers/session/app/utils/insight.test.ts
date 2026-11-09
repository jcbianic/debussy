import { test } from "node:test";
import assert from "node:assert/strict";
import { changeTotals, contextTone, splitPath } from "./insight.ts";

test("the context's level is the tone of its name", () => {
  assert.deepEqual((["ok", "warn", "bad"] as const).map(contextTone), ["ok", "warn", "bad"]);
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
