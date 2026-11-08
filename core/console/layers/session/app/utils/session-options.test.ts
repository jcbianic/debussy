import { test } from "node:test";
import assert from "node:assert/strict";
import { EFFORTS, MODELS, canStart, modelLabel, toRequest } from "./session-options.ts";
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
  const r = toRequest({ ...emptyNewSession(), name: "  ", text: " salut ", cwd: " /w ", role: " reviewer ", effort: "high" });
  assert.deepEqual([r.name, r.text], ["", "salut"]);
  assert.deepEqual(r.start, { cwd: "/w", model: "", effort: "high", role: "reviewer", thread: "" });
});

test("modelLabel adds the effort only when it was chosen", () => {
  assert.equal(modelLabel({ model: "sonnet", effort: "" }), "sonnet");
  assert.equal(modelLabel({ model: "opus", effort: "high" }), "opus · high");
  assert.equal(modelLabel({ model: "opus" }), "opus");
});
