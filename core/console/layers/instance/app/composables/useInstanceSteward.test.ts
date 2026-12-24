import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, startEach, tick } from "../../../../test/composable.ts";
import { useInstanceSteward } from "./useInstanceSteward.ts";

startEach(import.meta.url);

const subject = { id: "s1", name: "sujet-1", status: "running", pending: 0, owner: "assignment:4" };
const persona = (name: string) => ({ id: name.toLowerCase(), name, function: "instance-steward", has_face: true });
const upkeep = (o: object) => gateway.on("GET /api/instance/upkeep", { phase: { state: "idle", kind: null }, ...o });

test("before a first subject: not born, no persona, but who holds the post is known", async () => {
  upkeep({ sessions: [], speaker: null, steward: persona("Claire") });
  const { result, unmount } = await mountComposable(() => useInstanceSteward());
  assert.deepEqual([result.born.value, result.agent.value?.name, result.persona.value], [false, "Claire", null]);
  await unmount();
});

test("once a subject made it born, who speaks in it comes with it: nothing else is read", async () => {
  upkeep({ sessions: [], speaker: null });
  const { result, unmount } = await mountComposable(() => useInstanceSteward());
  upkeep({ sessions: [subject], speaker: persona("Claire"), steward: persona("Nadia") });
  await tick(10_000);
  assert.deepEqual([result.born.value, result.persona.value?.name, result.agent.value?.name], [true, "Claire", "Nadia"]);
  assert.deepEqual([...new Set(gateway.calls.map((c) => c.path))], ["/api/instance/upkeep"]);
  await unmount();
});
