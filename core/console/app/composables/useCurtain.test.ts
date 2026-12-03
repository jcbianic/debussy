import { test } from "node:test";
import assert from "node:assert/strict";
import { mountComposable, nuxt, settle, shallowRef, startEach } from "../../test/composable.ts";
import { useCurtain } from "./useCurtain.ts";

startEach(import.meta.url);

const KEY = "debussy-curtain-kept";
const SCENE = '<svg class="curtain__layer" viewBox="0 0 480 300" style="--sk-x:0;--sk-y:0;--sk-w:480;--sk-h:300" aria-hidden="true"><path class="curtain__moon" d="M1 1h4"/></svg>\n';
const keep = (o: object) => localStorage.setItem(KEY, JSON.stringify({ v: 1, scene: SCENE, name: "Medicis", version: "1.2.3", language: "fr", ...o }));
const stored = () => JSON.parse(localStorage.getItem(KEY)!);

test("nothing is read before the mount's turn: null, then what the browser kept", async () => {
  localStorage.clear(); keep({});
  const { result, unmount } = await mountComposable(() => useCurtain());
  assert.deepEqual(result.value, { v: 1, scene: SCENE, name: "Medicis", version: "1.2.3", language: "fr" });
  await unmount();
});

test("nothing kept, an unknown format version or broken JSON: null", async () => {
  for (const raw of [null, JSON.stringify({ v: 2, scene: SCENE }), "{nope"]) {
    localStorage.clear(); nuxt.states.clear();
    if (raw !== null) localStorage.setItem(KEY, raw);
    const { result, unmount } = await mountComposable(() => useCurtain());
    assert.equal(result.value, null, String(raw));
    await unmount();
  }
});

test("a kept scene that no longer passes sceneOr gives the lake (scene null), the name is kept", async () => {
  localStorage.clear(); nuxt.states.clear(); keep({ scene: "<script>alert(1)</script>" });
  const { result, unmount } = await mountComposable(() => useCurtain());
  assert.equal(result.value?.scene, null);
  assert.equal(result.value?.name, "Medicis");
  await unmount();
});

test("fresh is written when it changes; a 422 (scene null) clears the kept scene; no answer (undefined) keeps it", async () => {
  localStorage.clear(); nuxt.states.clear();
  const fresh = shallowRef<{ scene?: string | null; name?: string | null; version?: string; language: string }>({ scene: SCENE, name: "Medicis", version: "1.0", language: "en" });
  const { result, unmount } = await mountComposable(() => useCurtain(fresh));
  assert.deepEqual(stored(), { v: 1, scene: SCENE, name: "Medicis", version: "1.0", language: "en" });
  assert.equal(result.value?.language, "en");
  fresh.value = { scene: undefined, name: "Medicis", version: "1.1", language: "en" };
  await settle();
  assert.equal(stored().scene, SCENE);
  assert.equal(stored().version, "1.1");
  fresh.value = { scene: null, name: "Medicis", version: "1.1", language: "en" };
  await settle();
  assert.equal(stored().scene, null);
  assert.equal(result.value?.scene, null);
  await unmount();
});

test("a fresh scene that does not pass sceneOr is never kept", async () => {
  localStorage.clear(); nuxt.states.clear();
  await (await mountComposable(() => useCurtain({ scene: "<script>x</script>", language: "fr" }))).unmount();
  assert.equal(stored().scene, null);
});

test("localStorage that throws: the lake, no error", async () => {
  localStorage.clear(); nuxt.states.clear();
  const real = Object.getOwnPropertyDescriptor(globalThis, "localStorage")!;
  const denied = { getItem() { throw new Error("denied"); }, setItem() { throw new Error("quota"); } };
  Object.defineProperty(globalThis, "localStorage", { value: denied, configurable: true });
  try {
    const read = await mountComposable(() => useCurtain());
    assert.equal(read.result.value, null);
    await read.unmount();
    nuxt.states.clear();
    const fed = await mountComposable(() => useCurtain({ scene: SCENE, language: "fr" }));
    assert.equal(fed.result.value?.scene, SCENE);   // drawn from memory for this page, though nothing could be written
    await fed.unmount();
  } finally { Object.defineProperty(globalThis, "localStorage", real); }
});

test("a fresh without name or version keeps the name and version kept, it does not blank them", async () => {
  localStorage.clear(); nuxt.states.clear(); keep({});
  await (await mountComposable(() => useCurtain({ language: "en" }))).unmount();
  assert.equal(stored().name, "Medicis");
  assert.equal(stored().version, "1.2.3");
});

test("a fresh read without an instance (name null) forgets the kept name; not read (undefined) keeps it", async () => {
  localStorage.clear(); nuxt.states.clear(); keep({});
  const fresh = shallowRef<{ name?: string | null; version?: string; language: string }>({ name: undefined, version: "1.2.3", language: "fr" });
  const { unmount } = await mountComposable(() => useCurtain(fresh));
  assert.equal(stored().name, "Medicis");
  fresh.value = { name: null, version: "1.2.3", language: "fr" };
  await settle();
  assert.equal(stored().name, null);
  await unmount();
});
