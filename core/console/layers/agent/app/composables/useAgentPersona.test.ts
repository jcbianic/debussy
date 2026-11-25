import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, startEach } from "../../../../test/composable.ts";
import { useAgentPersona } from "./useAgentPersona.ts";

startEach(import.meta.url);

test("casting sends the word, then reads the personas and the page again; an empty word is none", async () => {
  gateway.on("PUT /api/agents/lead/persona", () => ({ id: "lead" }));
  gateway.on("GET /api/avatars", () => [{ name: "a.png", source: "s", state: "pulled", version: "v", update: "" }, { name: "b.png", source: "s", state: "offered", version: "", update: "" }]);
  gateway.on("GET /api/personas", () => [{ word: "farrenc", name: "Farrenc", face: "", personality: "", agent: "", agent_name: "" }]);
  let read = 0;
  const { result, unmount } = await mountComposable(() => useAgentPersona(ref("lead"), async () => { read++; }));
  assert.equal(await result.cast("farrenc"), true);
  assert.equal(await result.cast(""), true);
  assert.deepEqual(gateway.to("PUT /api/agents/lead/persona").map((c) => c.body), [{ persona: "farrenc" }, { persona: "" }]);
  assert.equal(read, 2);
  assert.equal(result.personas.value[0]!.word, "farrenc");
  assert.deepEqual(result.faces.value, ["avatars/a.png"]);   // pulled ones only
  await unmount();
});

test("a persona is created without a word and rewritten with one, its fields trimmed; a rename and a removal go to their routes", async () => {
  gateway.on("POST /api/personas", () => ({ word: "ravel" }));
  gateway.on("PUT /api/personas/ravel", () => ({ word: "ravel" }));
  gateway.on("POST /api/personas/ravel/rename", () => ({ word: "satie" }));
  gateway.on("DELETE /api/personas/satie", () => null);
  gateway.on("GET /api/avatars", () => []);
  gateway.on("GET /api/personas", () => []);
  const { result, unmount } = await mountComposable(() => useAgentPersona(ref("lead"), async () => {}));
  await result.write("", " Ravel ", "", " Précis. ");
  await result.write("ravel", "Ravel", "avatars/r.png", "Sobre.");
  await result.rename("ravel", " satie ");
  await result.drop("satie");
  assert.deepEqual(gateway.to("POST /api/personas")[0]!.body, { name: "Ravel", face: "", personality: "Précis." });
  assert.deepEqual(gateway.to("PUT /api/personas/ravel")[0]!.body, { name: "Ravel", face: "avatars/r.png", personality: "Sobre." });
  assert.deepEqual(gateway.to("POST /api/personas/ravel/rename")[0]!.body, { to: "satie" });
  assert.equal(gateway.to("DELETE /api/personas/satie").length, 1);
  await unmount();
});

test("a refusal says why, as the brick said it, and reads nothing again", async () => {
  gateway.on("PUT /api/agents/lead/persona", () => { throw gateway.failure(409, "Farrenc joue déjà cette persona"); });
  let read = 0;
  const { result, unmount } = await mountComposable(() => useAgentPersona(ref("lead"), async () => { read++; }));
  assert.equal(await result.cast("farrenc"), false);
  assert.match(result.failure.value, /Farrenc joue déjà cette persona/);
  assert.equal(read, 0);
  await unmount();
});
