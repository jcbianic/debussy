import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, nuxt, tick, startEach } from "../../test/composable.ts";
import { usePersona } from "./usePersona.ts";

startEach(import.meta.url);

const ravel = { id: "lead", name: "Ravel", has_face: true, function: "handler" };
const route = (owner: string) => `GET /api/assignments/${encodeURIComponent(owner)}/persona`;

test("the persona of an owner is read once, and never read again", async () => {
  gateway.on(route("assignment:1"), ravel);
  const { result, unmount } = await mountComposable(() => usePersona(() => "assignment:1"));
  assert.deepEqual(result.persona.value, ravel);
  await tick(10_000);
  assert.equal(gateway.to(route("assignment:1")).length, 1);
  await unmount();
});

test("no owner yet reads nothing; the owner, once known, is read; another owner is read in its turn", async () => {
  gateway.on(route("assignment:1"), ravel);
  gateway.on(route("assignment:2"), { ...ravel, id: "scout", name: "Satie" });
  const owner = ref("");
  const { result, unmount } = await mountComposable(() => usePersona(owner));
  const shown = () => result.persona.value?.name ?? null;
  assert.equal(gateway.calls.length, 0);
  assert.equal(shown(), null);
  owner.value = "assignment:1";
  await tick(0);
  assert.equal(shown(), "Ravel");
  owner.value = "assignment:2";
  await tick(0);
  assert.equal(shown(), "Satie");
  assert.equal(gateway.calls.length, 2);
  await unmount();
});

test("an owner no agent is (the Director's, a sub-session's) has no persona: null is the answer, and a failed read says as much", async () => {
  gateway.on(route("director"), null);
  const { result, unmount } = await mountComposable(() => usePersona(() => "director"));
  assert.equal(result.persona.value, null);
  assert.equal(gateway.to(route("director")).length, 1);
  await tick(10_000);
  assert.equal(gateway.to(route("director")).length, 1);
  await unmount();
  const failing = await mountComposable(() => usePersona(() => "assignment:9"));
  assert.equal(failing.result.persona.value, null);
  await failing.unmount();
});

test("a session over (401) leads back to the door, as every read does, before the persona is given up", async () => {
  gateway.on(route("assignment:3"), () => { throw gateway.failure(401, "session finie"); });
  nuxt.route.fullPath = "/sessions/s1";
  const { result, unmount } = await mountComposable(() => usePersona(() => "assignment:3"));
  assert.equal(result.persona.value, null);
  assert.deepEqual(nuxt.navigations, [{ path: "/login", query: { then: "/sessions/s1" } }]);
  await unmount();
});

test("the conversation waits a moment for who speaks in it, once it says whose it is, to be drawn with them", async () => {
  gateway.on(route("assignment:1"), ravel);
  const owner = ref("");
  let read!: () => void;
  const { result, unmount } = await mountComposable(() => usePersona(owner, new Promise<void>((r) => { read = r; })));
  let ready = false;
  void result.ready.then(() => { ready = true; });
  await tick(1_000);
  assert.equal(ready, false, "whose session it is is not known yet");
  owner.value = "assignment:1";
  read();
  await tick(0);
  assert.deepEqual([ready, result.persona.value?.name], [true, "Ravel"]);
  await unmount();
});
