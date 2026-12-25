import { test } from "node:test";
import assert from "node:assert/strict";
import { agentFaceUrl, agentVoice, directorVoice, initialOf, nameAndTitle, personaName } from "./persona.ts";
import { tongueOf } from "../../test/i18n.ts";

test("an agent's face is served by the gateway, from its id", () => {
  assert.equal(agentFaceUrl("lead"), "/api/agents/lead/face");
  assert.equal(agentFaceUrl("a b"), "/api/agents/a%20b/face");
});

test("a Director's face is served at the address of its version, which another image changes; without one, there is none to ask", () => {
  const as = (avatar: string) => directorVoice({ key: "director:jc", name: "jc", avatar }, tongueOf("fr"));
  assert.deepEqual(as("jc-1"), { name: "jc", face: "/api/director/avatar?v=jc-1" });
  assert.equal(as("jc-2").face, "/api/director/avatar?v=jc-2");
  assert.equal(as("").face, null);
  assert.deepEqual(directorVoice(null, tongueOf("en")), { name: "Director", face: null });
});

test("who speaks is named by its persona, or generically while nobody is known", () => {
  assert.equal(personaName({ id: "lead", name: "Ravel", has_face: false }), "Ravel");
  assert.equal(personaName(null), "Claude");
});

test("with no persona, the agent is named after the session's harness, not after Claude by default", () => {
  assert.equal(personaName(null, "vibe"), "Mistral Vibe");
  assert.equal(personaName(null, "claude"), "Claude");
  assert.equal(personaName({ id: "lead", name: "Ravel", has_face: false }, "vibe"), "Ravel");
});

test("a Vibe session's agent has no Claude logo and no network resource", () => {
  assert.deepEqual(agentVoice(null, "vibe"), { name: "Mistral Vibe", face: null });
  assert.deepEqual(agentVoice(null, "claude"), { name: "Claude", face: "/providers/claude.svg" });
  assert.equal(agentVoice({ id: "lead", name: "Ravel", has_face: true }, "vibe").name, "Ravel");
});

test("393:C8 an agent is told by its name and its title, in a tooltip or in an option, and by its name alone, with no comma nor dash, when it has no title", () => {
  const tongue = tongueOf("fr");
  const clara = { name: "Clara Schumann", title: "Product Owner" };
  assert.equal(nameAndTitle(clara, "tip", tongue), "Clara Schumann, Product Owner");
  assert.equal(nameAndTitle(clara, "option", tongue), "Clara Schumann — Product Owner");
  assert.equal(nameAndTitle({ name: "Schubert", title: "" }, "tip", tongue), "Schubert");
  assert.equal(nameAndTitle({ name: "Schubert" }, "option", tongue), "Schubert");
});

test("the initial is the first letter of the name, whole, or « ? » for an empty name", () => {
  assert.equal(initialOf("Élodie"), "É");
  assert.equal(initialOf("  ravel"), "R");
  assert.equal(initialOf("😀 x"), "😀");
  assert.equal(initialOf(""), "?");
});
