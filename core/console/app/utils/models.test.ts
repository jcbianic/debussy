import { test } from "node:test";
import assert from "node:assert/strict";
import { EFFORTS, MODELS, modelName } from "./models.ts";

test("the first choice of each list is the default, the empty value", () => {
  assert.equal(MODELS[0]?.id, "");
  assert.equal(EFFORTS[0]?.id, "");
  assert.deepEqual(MODELS.slice(1).map((m) => m.id), ["fable", "opus", "sonnet", "haiku"]);
  assert.deepEqual(EFFORTS.slice(1).map((e) => e.id), ["low", "medium", "high", "xhigh", "max"]);
});

test("modelName reads a model id as a person does: the family and its version; anything else as it is", () => {
  assert.equal(modelName("claude-sonnet-5-5"), "Sonnet 5.5");
  assert.equal(modelName("claude-fable-5-1"), "Fable 5.1");
  assert.equal(modelName("claude-opus-4-20250514"), "Opus 4");
  assert.equal(modelName("claude-haiku-4-5-20251001"), "Haiku 4.5");
  assert.equal(modelName("claude-opus"), "claude-opus");
  assert.equal(modelName("sonnet"), "sonnet");
});
