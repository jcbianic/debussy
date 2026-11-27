import { test } from "node:test";
import assert from "node:assert/strict";
import { effortSource, handWritten, headCount, modelSource, pressed, type AgentSettings } from "./agentSettings.ts";

const s = (o: Partial<AgentSettings>): AgentSettings => ({ model: "sonnet", model_from: "instance", effort: "", effort_from: "harness", ...o });

test("the fold's head says what will run: the model alone, with the effort when the file writes one", () => {
  assert.deepEqual(headCount(s({}), "claude"), { text: "sonnet" });
  assert.deepEqual(headCount(s({ model: "opus", model_from: "agent", effort: "high", effort_from: "agent" }), "claude"), { text: "opus · high" });
});

test("a model written by hand outside the list is read as a person says it in the head", () => {
  assert.deepEqual(headCount(s({ model: "claude-opus-5-5", model_from: "agent" }), "claude"), { text: "Opus 5.5" });
});

test("an agent on Vibe says « Vibe's defaults » in the head, whatever its file holds", () => {
  assert.deepEqual(headCount(s({ model: "", model_from: "harness" }), "vibe"), { key: "agent.settings.vibeCount" });
});

test("a segment is pressed only for what the file writes: « Default » (empty) when the value comes from the instance or the harness", () => {
  assert.deepEqual(pressed(s({})), { model: "", effort: "" });
  assert.deepEqual(pressed(s({ model: "opus", model_from: "agent", effort: "max", effort_from: "agent" })), { model: "opus", effort: "max" });
});

test("a model the list does not hold is the sixth segment, its id; one the list holds, or none, is not", () => {
  assert.equal(handWritten(s({ model: "claude-opus-5-5", model_from: "agent" })), "claude-opus-5-5");
  assert.equal(handWritten(s({ model: "opus", model_from: "agent" })), "");
  assert.equal(handWritten(s({ model: "claude-opus-5-5", model_from: "instance" })), "");   // the instance's default is no hand-written line
});

test("the model's source line: the instance's default with its id, fixed for the agent, hand-written outside the list, or the harness's", () => {
  assert.deepEqual(modelSource(s({})), { code: "sonnet", key: "agent.settings.from.instance" });
  assert.deepEqual(modelSource(s({ model: "opus", model_from: "agent" })), { key: "agent.settings.from.agent" });
  assert.deepEqual(modelSource(s({ model: "claude-opus-5-5", model_from: "agent" })), { code: "claude-opus-5-5", key: "agent.settings.from.hand" });
  assert.deepEqual(modelSource(s({ model: "", model_from: "harness" })), { key: "agent.settings.from.vibe" });
});

test("the effort's source line: the level's name and its id, or the default of the harness", () => {
  assert.deepEqual(effortSource(s({ effort: "high", effort_from: "agent" }), "claude"), { lead: "shell.effort.high", code: "high" });
  assert.deepEqual(effortSource(s({}), "claude"), { key: "agent.settings.from.claude" });
  assert.deepEqual(effortSource(s({}), "vibe"), { key: "agent.settings.from.vibe" });
});
