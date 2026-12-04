import { test } from "node:test";
import assert from "node:assert/strict";
import { emptyTuning, locked, pickHarness, pickValue, tuningRequest, tuningShown, type Tuned } from "./cardTuning.ts";

const tuned = (more: Partial<Tuned> = {}): Tuned => ({
  harness: "claude", harness_from: "agent", model: "opus", model_from: "agent", effort: "high", effort_from: "agent", cleared: [], unheld: [], agent_file: true,
  harnesses: [{ harness: "claude", name: "Claude Code", default: true, models: true, why: "" }, { harness: "vibe", name: "Mistral Vibe", default: false, models: false, why: "" }],
  ...more,
});

test("353:C1 untouched, the summary says the agent's defaults and nothing is requested", () => {
  const shown = tuningShown(tuned(), emptyTuning());
  assert.deepEqual([shown.harness, shown.model, shown.effort, shown.count, shown.from], ["claude", "opus", "high", 0, "agent"]);
  assert.equal(tuningRequest(tuned(), emptyTuning()), undefined);
});

test("353:C1 an agent with a file says its own defaults, even when the file names no harness; one with no file says the instance's", () => {
  assert.equal(tuningShown(tuned({ harness_from: "instance" }), emptyTuning()).from, "agent");
  assert.equal(tuningShown(tuned({ agent_file: false, harness_from: "instance", model_from: "instance", effort_from: "harness", effort: "" }), emptyTuning()).from, "instance");
});

test("353:C3 a model chosen is the value, its origin says it was chosen, the count follows and the request carries it alone", () => {
  const d = pickValue(emptyTuning(), tuned(), "model", "sonnet");
  const shown = tuningShown(tuned(), d);
  assert.deepEqual([shown.model, shown.origin.model, shown.origin.effort, shown.count], ["sonnet", "chosen", "agent", 1]);
  assert.deepEqual(tuningRequest(tuned(), d), { model: "sonnet" });
  assert.equal(tuningShown(tuned(), pickValue(d, tuned(), "model", "")).origin.model, "agent", "back to the default");
});

test("353:C4 a harness without models is locked, asks no model nor effort, and the choices made for Claude come back", () => {
  let d = pickValue(pickValue(emptyTuning(), tuned(), "model", "sonnet"), tuned(), "effort", "xhigh");
  d = pickHarness(d, tuned(), "vibe");
  assert.equal(locked(tuned(), d), true);
  assert.deepEqual(tuningRequest(tuned(), d), { harness: "vibe" });
  assert.equal(tuningShown(tuned(), d).count, 1);
  d = pickHarness(d, tuned(), "claude");   // the agent's own harness is the default: nothing chosen for the harness
  assert.equal(locked(tuned(), d), false);
  assert.deepEqual(tuningRequest(tuned(), d), { model: "sonnet", effort: "xhigh" });
});

test("353:C4 a harness other than the agent's, with models, keeps its own drafts apart", () => {
  const two = tuned({ harnesses: [...tuned().harnesses.slice(0, 1), { harness: "x", name: "X", default: false, models: true, why: "" }] });
  let d = pickValue(emptyTuning(), two, "model", "sonnet");
  d = pickHarness(d, two, "x");
  assert.equal(tuningShown(two, d).model, "opus", "the other harness starts from the defaults");
  d = pickValue(d, two, "model", "haiku");
  assert.deepEqual(tuningRequest(two, d), { harness: "x", model: "haiku" });
  assert.deepEqual(tuningRequest(two, pickHarness(d, two, "claude")), { model: "sonnet" });
});
