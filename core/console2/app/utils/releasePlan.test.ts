import assert from "node:assert/strict";
import { test } from "node:test";
import { droppedIds, movedIds, planAddCommand } from "./releasePlan.ts";

test("monter et descendre échangent deux voisines, jamais au-delà des bords", () => {
  assert.deepEqual(movedIds(["a", "b", "c"], "b", -1), ["b", "a", "c"]);
  assert.deepEqual(movedIds(["a", "b", "c"], "b", 1), ["a", "c", "b"]);
  assert.equal(movedIds(["a", "b"], "a", -1), null);
  assert.equal(movedIds(["a", "b"], "b", 1), null);
  assert.equal(movedIds(["a", "b"], "z", 1), null);
});

test("déposer une planifiée sur une autre la place à sa position", () => {
  assert.deepEqual(droppedIds(["a", "b", "c"], "a", "c"), ["b", "c", "a"]);
  assert.deepEqual(droppedIds(["a", "b", "c"], "c", "a"), ["c", "a", "b"]);
  assert.equal(droppedIds(["a", "b"], "a", "a"), null);
  assert.equal(droppedIds(["a", "b"], "a", "z"), null);
});

test("le formulaire d'ajout : titre rogné et obligatoire, direction facultative", () => {
  assert.deepEqual(planAddCommand({ type: "minor", title: " T ", direction: " " }), { command: { kind: "release-plan-add", type: "minor", title: "T" } });
  assert.deepEqual(planAddCommand({ type: "patch", title: "T", direction: "D" }), { command: { kind: "release-plan-add", type: "patch", title: "T", direction: "D" } });
  assert.deepEqual(planAddCommand({ type: "patch", title: "  ", direction: "" }), { field: "title" });
  assert.deepEqual(planAddCommand({ type: "patch", title: "x".repeat(201), direction: "" }), { field: "title" });
  assert.deepEqual(planAddCommand({ type: "patch", title: "t", direction: "x".repeat(201) }), { field: "direction" });
});
