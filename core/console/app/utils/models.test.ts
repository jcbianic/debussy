import { test } from "node:test";
import assert from "node:assert/strict";
import { EFFORTS, MODELS, effortSegments, modelChoiceLabel, modelName } from "./models.ts";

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

test("effortSegments gives each effort but the default its level, one to five, and its words as hint", () => {
  const say = (k: string) => k;
  const segments = effortSegments(say);
  assert.deepEqual(segments.map((s) => [s.id, s.level]), [["", undefined], ["low", 1], ["medium", 2], ["high", 3], ["xhigh", 4], ["max", 5]]);
  assert.equal(segments[3]?.hint, segments[3]?.label);
  assert.equal("hint" in segments[0]!, false);
});

test("modelChoiceLabel says a model of the list by its label and any other as modelName does", () => {
  const say = (k: string) => `<${k}>`;
  assert.equal(modelChoiceLabel("sonnet", say), "<shell.model.sonnet>");
  assert.equal(modelChoiceLabel("claude-opus-5-5", say), "Opus 5.5");
});
