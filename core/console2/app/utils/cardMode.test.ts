import { test } from "node:test";
import assert from "node:assert/strict";
import { cardMode } from "./cardMode.ts";

test("la démo simule tout et nomme les sessions ; le cœur dit ce que le cœur fait", () => {
  const demo = cardMode(true), core = cardMode(false);
  assert.deepEqual(
    [demo.simulated, demo.namesSessions, demo.wireframesDrawn, demo.annotatesArtifacts, demo.feedbackToSession, demo.simulatedConversation, demo.tabsFollowFeatures],
    [true, true, true, true, true, true, true],
  );
  assert.deepEqual(
    [core.simulated, core.namesSessions, core.wireframesDrawn, core.annotatesArtifacts, core.feedbackToSession, core.simulatedConversation, core.tabsFollowFeatures],
    [false, false, false, false, false, false, false],
  );
});

test("un cœur recadre, rend le choix final, lit les écrans et le post-mortem du cœur ; la démo fait l'inverse", () => {
  const demo = cardMode(true), core = cardMode(false);
  for (const k of ["answerReframes", "clarifyIsAsync", "choiceIsFinal", "screensFromProofs", "postmortemFromCore", "taskThreadLabel"] as const) {
    assert.equal(core[k], true, k);
    assert.equal(demo[k], false, k);
  }
});
