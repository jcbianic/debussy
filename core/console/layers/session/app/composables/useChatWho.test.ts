import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, startEach } from "../../../../test/composable.ts";
import { useChatWho } from "./useChatWho.ts";

startEach(import.meta.url);

const lead = { id: "lead", name: "Ravel", has_face: true, function: "orchestrator" };

test("it gives the Director and the persona of each session that wrote", async () => {
  gateway.on("GET /api/director/persona", { name: "jc", has_avatar: true });
  gateway.on("GET /api/sessions/s9", { session: { id: "s9", owner: "assignment:1" } });
  gateway.on("GET /api/assignments/assignment%3A1/persona", lead);
  const messages = ref([{ sender: "director" }, { sender: "s9" }, { sender: "s9" }, { sender: "external" }]);
  const { result, unmount } = await mountComposable(() => useChatWho(() => messages.value));
  assert.deepEqual(result.value, { director: { name: "jc", has_avatar: true }, agents: { s9: lead } });
  assert.equal(gateway.to("GET /api/sessions/s9").length, 1);
  await unmount();
});

test("failed reads give no Director and no persona, and no messages read no sender", async () => {
  const { result, unmount } = await mountComposable(() => useChatWho(() => undefined));
  assert.deepEqual(result.value, { director: null, agents: {} });
  assert.equal(gateway.to("GET /api/sessions/s9").length, 0);
  await unmount();
});
