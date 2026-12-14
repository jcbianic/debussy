import { test } from "node:test";
import assert from "node:assert/strict";
import { artifactMarks } from "./boardArtifacts.ts";

const gate = (by: string, state: string, more = {}) => ({ by, state, label: state.toUpperCase(), decision: "", decision_label: "", ...more });
const framing = [gate("deposit", "go", { label: "En attente du Go" }), gate("verdict", "plan", { label: "Plan", decision: "framing", decision_label: "Verdict de cadrage" }), gate("verdict", "implement", { label: "Implémentation", decision: "framing", decision_label: "Verdict de cadrage" })];

test("533:C3 the marks follow the path: required, then the verdict grouped over its states", () => {
  assert.deepEqual(artifactMarks({ optional: false, gates: framing }), [
    { kind: "required", states: ["En attente du Go"] },
    { kind: "decision", states: ["Plan", "Implémentation"], label: "Verdict de cadrage", verdict: true, ifDeposited: false },
  ]);
});

test("533:C3 an optional artifact leads with « optional », its demand and its decision said if deposited", () => {
  const demo = [gate("demand", "validation", { label: "À valider" }), gate("verdict", "landing", { label: "Atterrissage", decision: "validation", decision_label: "Validation" })];
  assert.deepEqual(artifactMarks({ optional: true, gates: demo }), [
    { kind: "optional" },
    { kind: "demandable", states: ["À valider"] },
    { kind: "decision", states: ["Atterrissage"], label: "Validation", verdict: false, ifDeposited: true },
  ]);
});

test("533:C3 two deposits make one mark, two decisions make two", () => {
  const pr = [gate("deposit", "review", { label: "Revue" }), gate("deposit", "landing", { label: "Atterrissage" })];
  assert.deepEqual(artifactMarks({ optional: false, gates: pr }), [{ kind: "required", states: ["Revue", "Atterrissage"] }]);
  const two = [gate("verdict", "a", { decision: "x", decision_label: "X" }), gate("verdict", "b", { decision: "y", decision_label: "Y" })];
  assert.equal(artifactMarks({ optional: false, gates: two }).length, 2);
});

test("533:C3 nothing asks it: « none »", () => {
  assert.deepEqual(artifactMarks({ optional: false, gates: [] }), [{ kind: "none" }]);
});
