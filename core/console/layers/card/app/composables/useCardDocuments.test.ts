import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, nuxt, settle, startEach } from "../../../../test/composable.ts";
import { useCardDocuments } from "./useCardDocuments.ts";

startEach(import.meta.url);

const source = (n: number, answer: unknown) => gateway.on(`GET /api/cards/42/artifacts/${n}/source`, answer);
const missing = () => { throw gateway.failure(404, "introuvable"); };
const read = Promise.resolve();

test("each text of the version shown is read once, line by line; an image is not, and what another version shares is not read again", async () => {
  source(5, { lines: ["# Cadrage", "", "Le but"] });
  source(8, { lines: ["la suite"] });
  const shown = ref({ form: "file", deposits: [{ id: 5, name: "cadrage.md" }, { id: 7, name: "visuel.png" }] });
  const { result, unmount } = await mountComposable(() => useCardDocuments(() => "42", () => shown.value, read));
  await settle();
  assert.deepEqual(result.documents.value, { texts: {}, sources: { 5: { lines: ["# Cadrage", "", "Le but"] } } });
  shown.value = { form: "file", deposits: [{ id: 5, name: "cadrage.md" }, { id: 8, name: "suite.md" }] };
  await settle();
  assert.deepEqual(Object.keys(result.documents.value.sources), ["5", "8"]);
  assert.deepEqual(gateway.calls.map((c) => c.path), ["/api/cards/42/artifacts/5/source", "/api/cards/42/artifacts/8/source"]);
  await unmount();
});

test("a text read is there at once when its version is shown again, whatever the tab did meanwhile", async () => {
  source(5, { lines: ["la première"] });
  source(8, { lines: ["la seconde"] });
  const shown = ref({ form: "file", deposits: [{ id: 5, name: "cadrage.md" }] });
  const { result, unmount } = await mountComposable(() => useCardDocuments(() => "42", () => shown.value, read));
  shown.value = { form: "file", deposits: [{ id: 8, name: "cadrage.md" }] };
  await settle();
  nuxt.data.delete("card-documents-42:5");   // as an act of the tab does: what was read before it is read again
  shown.value = { form: "file", deposits: [{ id: 5, name: "cadrage.md" }] };
  assert.deepEqual(result.documents.value.sources[5], { lines: ["la première"] });
  await settle();
  assert.deepEqual(gateway.calls.map((c) => c.path), ["/api/cards/42/artifacts/5/source", "/api/cards/42/artifacts/8/source"]);
  await unmount();
});

test("a text that cannot be read line by line is shown as it is; one that cannot be read at all says so", async () => {
  source(5, missing);
  source(6, missing);
  gateway.on("GET /api/cards/42/artifacts/5", "tel quel");
  gateway.on("GET /api/cards/42/artifacts/6", missing);
  const { result, unmount } = await mountComposable(() => useCardDocuments(() => "42", () => ({ form: "file", deposits: [{ id: 5, name: "notes.txt" }, { id: 6, name: "autre.txt" }] }), read));
  await settle();
  assert.deepEqual(result.documents.value.sources, {});
  assert.equal(result.documents.value.texts[5], "tel quel");
  assert.match(result.documents.value.texts[6]!, /ne se lit pas/);
  await unmount();
});

test("a form that is no file has no text to read, nor does a card not read yet", async () => {
  const shown = ref<{ form?: string; deposits: { id: number; name: string }[] }>({ deposits: [] });
  const { result, unmount } = await mountComposable(() => useCardDocuments(() => "42", () => shown.value, read));
  shown.value = { form: "prototype", deposits: [{ id: 5, name: "index.html" }] };
  await settle();
  assert.deepEqual([gateway.calls.length, result.documents.value], [0, { texts: {}, sources: {} }]);
  await unmount();
});
