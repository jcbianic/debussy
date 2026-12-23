import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, settle, startEach, tick } from "../../../../test/composable.ts";
import { useInstanceSteward } from "./useInstanceSteward.ts";

startEach(import.meta.url);

const subject = { id: "s1", name: "sujet-1", status: "running", pending: 0, owner: "assignment:4" };
const persona = { id: "claire", name: "Claire", function: "instance-steward", has_face: true };

test("before a first subject: not born, no persona asked", async () => {
  gateway.on("GET /api/instance/upkeep", { phase: { state: "idle", kind: null }, sessions: [], steward: persona });
  const { result, unmount } = await mountComposable(() => useInstanceSteward());
  assert.equal(result.born.value, false);
  assert.equal(result.agent.value?.name, "Claire", "who holds the post is known before it is born");
  assert.equal(result.persona.value, null);
  assert.ok(!gateway.calls.some((c) => c.path.includes("/assignments")));
  await unmount();
});

test("once a subject made it born: its persona on duty is read, and only once", async () => {
  gateway.on("GET /api/instance/upkeep", { phase: { state: "idle", kind: null }, sessions: [] });
  gateway.on("GET /api/assignments/assignment%3A4/persona", persona);
  const { result, unmount } = await mountComposable(() => useInstanceSteward());
  gateway.on("GET /api/instance/upkeep", { phase: { state: "idle", kind: null }, sessions: [subject] });
  await tick(2000);
  await settle();
  assert.equal(result.born.value, true);
  assert.equal(result.persona.value?.name, "Claire");
  await tick(4000);
  assert.equal(gateway.to("GET /api/assignments/assignment%3A4/persona").length, 1);
  await unmount();
});

test("a failed read of the persona leaves it without persona, not broken", async () => {
  gateway.on("GET /api/instance/upkeep", { phase: { state: "idle", kind: null }, sessions: [subject] });
  const { result, unmount } = await mountComposable(() => useInstanceSteward());
  assert.equal(result.born.value, true);
  assert.equal(result.persona.value, null);
  await unmount();
});

test("ready waits for the steward and its persona of an instance already born: what the server draws is what it read", async () => {
  gateway.on("GET /api/instance/upkeep", { phase: { state: "idle", kind: null }, sessions: [subject] });
  gateway.on("GET /api/assignments/assignment%3A4/persona", persona);
  const { result, unmount } = await mountComposable(() => useInstanceSteward());
  await result.ready;
  assert.equal(result.persona.value?.name, "Claire");
  await unmount();
});
