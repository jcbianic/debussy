import { test } from "node:test";
import assert from "node:assert/strict";
import { canStart, modelLabel, sessionModel, toRequest } from "./session-options.ts";
import { emptyNewSession } from "./sessions.ts";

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

test("sessionModel: the harness without a declared model shows « not declared », never Claude's default", () => {
  assert.equal(sessionModel({ model: "sonnet", effort: "", harness: "vibe" }, "non déclaré"), "non déclaré");
  assert.equal(sessionModel({ model: "sonnet", effort: "high", harness: "claude" }, "non déclaré"), "sonnet · high");
  assert.equal(sessionModel({ model: "opus", harness: "" }, "non déclaré"), "opus");
});
