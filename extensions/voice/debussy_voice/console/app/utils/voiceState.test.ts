import { test } from "node:test";
import assert from "node:assert/strict";
import { voiceFailure, voiceSpaced, voiceText } from "./voiceState.ts";

test("each state of a dictation is said in French, the server's own words kept for a refusal", () => {
  assert.match(voiceText("listening"), /J'écoute/);
  assert.match(voiceText("denied"), /Micro refusé/);
  assert.match(voiceText("no-engine"), /moteur/);
  assert.match(voiceText("no-model"), /modèle/);
  assert.equal(voiceText("ready"), "");
  assert.equal(voiceText("busy", "une transcription est déjà en cours"), "une transcription est déjà en cours");
  assert.match(voiceText("failed"), /a échoué/);
});

test("a refusal of the route says what is missing or busy, else that it failed", () => {
  const refusal = (statusCode: number, code: string) => ({ statusCode, data: { code, detail: "pourquoi" } });
  assert.deepEqual(voiceFailure(refusal(404, "ENGINE")), { state: "no-engine", message: "pourquoi" });
  assert.equal(voiceFailure(refusal(404, "MODEL")).state, "no-model");
  assert.equal(voiceFailure(refusal(409, "BUSY")).state, "busy");
  assert.deepEqual(voiceFailure(refusal(409, "TIMEOUT")), { state: "failed", message: "pourquoi" });
  assert.deepEqual(voiceFailure(new Error("réseau")), { state: "failed", message: "" });
});

test("the text is set apart from what comes before it by one space, and by none at the start or after a space", () => {
  assert.equal(voiceSpaced("", "bonjour"), "bonjour");
  assert.equal(voiceSpaced("Salut", "bonjour"), " bonjour");
  assert.equal(voiceSpaced("Salut ", "bonjour"), "bonjour");
  assert.equal(voiceSpaced("ligne\n", "bonjour"), "bonjour");
});
