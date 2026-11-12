import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, settle, startEach, tick } from "../../../../test/composable.ts";
import { useInstanceMaster } from "./useInstanceMaster.ts";

startEach(import.meta.url);

const subject = { id: "s1", name: "sujet-1", status: "running", pending: 0 };
const persona = { id: "claire", name: "Claire", function: "instance-master", has_face: true };

test("before a first subject: not born, no persona asked", async () => {
  gateway.on("GET /api/instance/upkeep", { phase: { state: "idle", kind: null }, sessions: [] });
  const { result, unmount } = await mountComposable(() => useInstanceMaster());
  assert.equal(result.born.value, false);
  assert.equal(result.persona.value, null);
  assert.ok(!gateway.calls.some((c) => c.path.includes("/assignments")));
  await unmount();
});

test("once a subject made it born: its persona on duty is read, and only once", async () => {
  gateway.on("GET /api/instance/upkeep", { phase: { state: "idle", kind: null }, sessions: [] });
  gateway.on("GET /api/assignments/instance-master", { assignment: { key: "assignment:4" }, sessions: [] });
  gateway.on("GET /api/assignments/assignment%3A4/persona", persona);
  const { result, unmount } = await mountComposable(() => useInstanceMaster());
  gateway.on("GET /api/instance/upkeep", { phase: { state: "idle", kind: null }, sessions: [subject] });
  await tick(2000);
  await settle();
  assert.equal(result.born.value, true);
  assert.equal(result.persona.value?.name, "Claire");
  await tick(4000);
  assert.equal(gateway.to("GET /api/assignments/instance-master").length, 1);
  await unmount();
});

test("a failed read of the master leaves it without persona, not broken", async () => {
  gateway.on("GET /api/instance/upkeep", { phase: { state: "idle", kind: null }, sessions: [subject] });
  const { result, unmount } = await mountComposable(() => useInstanceMaster());
  assert.equal(result.born.value, true);
  assert.equal(result.persona.value, null);
  await unmount();
});

test("ready waits for the master of an instance already born: what the server draws is what it read", async () => {
  gateway.on("GET /api/instance/upkeep", { phase: { state: "idle", kind: null }, sessions: [subject] });
  gateway.on("GET /api/assignments/instance-master", { assignment: { key: "assignment:4" }, sessions: [] });
  gateway.on("GET /api/assignments/assignment%3A4/persona", persona);
  const { result, unmount } = await mountComposable(() => useInstanceMaster());
  await result.ready;
  assert.ok(gateway.to("GET /api/assignments/instance-master").length > 0);
  await tick(2000);
  await settle();
  assert.equal(result.persona.value?.name, "Claire");
  await unmount();
});
