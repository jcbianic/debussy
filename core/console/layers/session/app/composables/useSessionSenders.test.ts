import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, tick, startEach } from "../../../../test/composable.ts";
import { useSessionSenders } from "./useSessionSenders.ts";

startEach(import.meta.url);

const lead = { id: "lead", name: "Ravel", has_face: true, function: "orchestrator" };

test("a sender session is read for its owner, whose persona it is; a sender no agent owns has none", async () => {
  gateway.on("GET /api/sessions/s9", { session: { id: "s9", owner: "assignment:1" } });
  gateway.on("GET /api/assignments/assignment%3A1/persona", lead);
  gateway.on("GET /api/sessions/s8", { session: { id: "s8", owner: "director" } });
  gateway.on("GET /api/assignments/director/persona", null);
  const { result, unmount } = await mountComposable(() => useSessionSenders(() => ["s8", "s9", "gone"]));   // gone: no route, the read fails
  assert.deepEqual(result.agents.value, { s8: null, s9: lead, gone: null });
  await tick(10_000);
  assert.equal(gateway.to("GET /api/sessions/s9").length, 1);
  await unmount();
});

test("no sender reads nothing; a new one is read in its turn", async () => {
  gateway.on("GET /api/sessions/s9", { session: { id: "s9", owner: "assignment:1" } });
  gateway.on("GET /api/assignments/assignment%3A1/persona", lead);
  const senders = ref<string[]>([]);
  const { result, unmount } = await mountComposable(() => useSessionSenders(senders));
  assert.equal(gateway.calls.length, 0);
  senders.value = ["s9"];
  await tick(0);
  assert.deepEqual(result.agents.value, { s9: lead });
  await unmount();
});
