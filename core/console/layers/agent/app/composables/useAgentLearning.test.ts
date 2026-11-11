import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, startEach } from "../../../../test/composable.ts";
import { useAgentLearning } from "./useAgentLearning.ts";

startEach(import.meta.url);

test("a learning launched sends the Director's choice, closes the dialog, empties it and reads the agent again", async () => {
  gateway.on("POST /api/agents/lead/learn", () => ({ outcome: "started", session: "id-1", name: "hr-1" }));
  let read = 0;
  const { result, unmount } = await mountComposable(() => useAgentLearning(ref("lead"), async () => { read++; }));
  result.open.value = true;
  result.form.value = { among: "last", last: 3 };
  assert.equal(await result.submit(), true);
  assert.deepEqual(gateway.to("POST /api/agents/lead/learn")[0]?.body, { among: "last", last: 3 });
  assert.equal(result.open.value, false);
  assert.deepEqual(result.form.value, { among: "version", last: 5 });
  assert.equal(read, 1);
  result.form.value = { among: "all", last: 3 };
  await result.submit();
  assert.deepEqual(gateway.to("POST /api/agents/lead/learn")[1]?.body, { among: "all" });   // the count only when it counts
  await unmount();
});

test("a learning the brick refuses keeps the dialog open, which says why, and reads nothing again", async () => {
  gateway.on("POST /api/agents/lead/learn", () => { throw gateway.failure(409, "aucune affectation de 'lead' à relire"); });
  let read = 0;
  const { result, unmount } = await mountComposable(() => useAgentLearning(ref("lead"), async () => { read++; }));
  result.open.value = true;
  assert.equal(await result.submit(), false);
  assert.match(result.failure.value, /à relire/);
  assert.equal(result.open.value, true);
  assert.equal(read, 0);
  await unmount();
});
