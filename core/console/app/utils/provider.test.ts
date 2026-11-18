import { test } from "node:test";
import assert from "node:assert/strict";
import { providerOf } from "./provider.ts";
import { agentVoice, providerVoice } from "./persona.ts";

test("the provider is read from the start of the model's name", () => {
  assert.equal(providerOf("claude-opus-5-5").name, "Claude");
  assert.equal(providerOf("gpt-5").name, "ChatGPT");
  assert.equal(providerOf("o3-mini").name, "ChatGPT");
  assert.equal(providerOf("mistral-large").name, "Mistral");
  assert.equal(providerOf("gemini-2.5-pro").name, "Gemini");
  assert.equal(providerOf("gpt-5").logo, "/providers/openai.svg");
});

test("an empty or unknown model is Claude, the one provider Debussy runs", () => {
  for (const m of [undefined, null, "", "  ", "llama-4"]) assert.equal(providerOf(m).name, "Claude");
});

test("nobody known speaks as the provider, by its name and its logo; a persona keeps its own", () => {
  assert.deepEqual(agentVoice(null), { name: "Claude", face: "/providers/claude.svg", function: "" });
  assert.equal(providerVoice("mistral-small").name, "Mistral");
  const v = agentVoice({ id: "lead", name: "Ravel", has_face: false, function: "orchestrator", function_name: "" });
  assert.deepEqual(v, { name: "Ravel", face: null, function: "orchestrator" });
});
