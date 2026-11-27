import { test } from "node:test";
import assert from "node:assert/strict";
import { sessionInForceFrozen, sessionInForceLines, sessionInForceState, sessionInForceWhen } from "./sessionInForce.ts";
import type { InForceView } from "./sessions.ts";

const view = (more: Partial<InForceView> = {}): InForceView => ({ kept: true, agent: "lead", run: 1, persona: "Tu t'appelles Alma.", text: "Tu mènes.", brief: "Le 7.", ...more });

test("the four states, in the order of their priority: not kept, free, bare, agent", () => {
  assert.equal(sessionInForceState(view({ kept: false, agent: "" })), "unkept");
  assert.equal(sessionInForceState(view({ agent: "" })), "free");
  assert.equal(sessionInForceState(view({ persona: "", text: "" })), "bare");
  assert.equal(sessionInForceState(view()), "agent");
  assert.equal(sessionInForceState(view({ persona: "", text: "Seul." })), "agent");
  assert.equal(sessionInForceState(view({ persona: "Seule.", text: "" })), "agent");
});

test("a text counts its lines, none for an empty one", () => {
  assert.equal(sessionInForceLines(""), 0);
  assert.equal(sessionInForceLines("une"), 1);
  assert.equal(sessionInForceLines("une\ndeux\ntrois"), 3);
});

test("the fixed sentence is for a session that has an agent, never a free one", () => {
  assert.equal(sessionInForceFrozen(view()), true);
  assert.equal(sessionInForceFrozen(view({ agent: "" })), false);
});

test("a text is in force since the start of the session at its first run, since the run that gave it after", () => {
  assert.deepEqual(sessionInForceWhen(view({ run: 1 })), { start: true, n: 1 });
  assert.deepEqual(sessionInForceWhen(view({ run: 3 })), { start: false, n: 3 });
});
