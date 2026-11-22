import { test } from "node:test";
import assert from "node:assert/strict";
import { EFFORTS, MODELS, canStart, modelLabel, modelName, sessionModel, toRequest } from "./session-options.ts";
import { emptyNewSession } from "./sessions.ts";

test("the first choice of each list is the default, the empty value", () => {
  assert.equal(MODELS[0]?.id, "");
  assert.equal(EFFORTS[0]?.id, "");
  assert.deepEqual(EFFORTS.slice(1).map((e) => e.id), ["low", "medium", "high", "xhigh", "max"]);
});

test("only the first message is required to start", () => {
  assert.equal(canStart(emptyNewSession()), false);
  assert.equal(canStart({ ...emptyNewSession(), text: "  " }), false);
  assert.equal(canStart({ ...emptyNewSession(), text: "bonjour" }), true);
});

test("the request trims what was typed, leaves an empty name empty and carries the start options", () => {
  const r = toRequest({ ...emptyNewSession(), name: "  ", text: " salut ", cwd: " /w ", role: " checker ", effort: "high" });
  assert.deepEqual([r.name, r.text], ["", "salut"]);
  assert.deepEqual(r.start, { cwd: "/w", model: "", effort: "high", role: "checker", thread: "" });
});

test("modelLabel adds the effort only when it was chosen", () => {
  assert.equal(modelLabel({ model: "sonnet", effort: "" }), "sonnet");
  assert.equal(modelLabel({ model: "opus", effort: "high" }), "opus · high");
  assert.equal(modelLabel({ model: "opus" }), "opus");
});

test("modelName reads a model id as a person does: the family and its version; anything else as it is", () => {
  assert.equal(modelName("claude-sonnet-5-5"), "Sonnet 5.5");
  assert.equal(modelName("claude-fable-5-1"), "Fable 5.1");
  assert.equal(modelName("claude-opus-4-20250514"), "Opus 4");
  assert.equal(modelName("claude-haiku-4-5-20251001"), "Haiku 4.5");
  assert.equal(modelName("claude-opus"), "claude-opus");
  assert.equal(modelName("sonnet"), "sonnet");
});

test("sessionModel: the harness without a declared model shows « not declared », never Claude's default", () => {
  assert.equal(sessionModel({ model: "sonnet", effort: "", harness: "vibe" }, "non déclaré"), "non déclaré");
  assert.equal(sessionModel({ model: "sonnet", effort: "high", harness: "claude" }, "non déclaré"), "sonnet · high");
  assert.equal(sessionModel({ model: "opus", harness: "" }, "non déclaré"), "opus");
});
