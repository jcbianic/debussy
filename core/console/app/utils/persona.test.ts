import { test } from "node:test";
import assert from "node:assert/strict";
import { agentFaceUrl, personaInitial, personaName } from "./persona.ts";

test("an agent's face is served by the gateway, from its id", () => {
  assert.equal(agentFaceUrl("lead"), "/api/agents/lead/face");
  assert.equal(agentFaceUrl("a b"), "/api/agents/a%20b/face");
});

test("who speaks is named by its persona, or generically while nobody is known", () => {
  assert.equal(personaName({ id: "lead", name: "Ravel", has_face: false, function: "", function_name: "" }), "Ravel");
  assert.equal(personaName(null), "Claude");
  assert.equal(personaInitial({ id: "lead", name: "ravel", has_face: false, function: "", function_name: "" }), "R");
  assert.equal(personaInitial(null), "C");
});
