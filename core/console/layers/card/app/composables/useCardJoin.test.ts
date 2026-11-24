import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, tick, startEach } from "../../../../test/composable.ts";
import { useCardJoin } from "./useCardJoin.ts";

startEach(import.meta.url);

const session = (id: string) => ({ session: { id, name: id, status: "done", archived: false }, runs: [], messages: [], steps: [] });

test("nothing is read while the panel is closed", async () => {
  gateway.on("GET /api/sessions/s9", session("s9"));
  const { unmount } = await mountComposable(() => useCardJoin(() => "s9", () => false));
  await tick(0);
  assert.equal(gateway.to("GET /api/sessions/s9").length, 0);
  await unmount();
});

test("the draft of a session survives a visit to another one", async () => {
  gateway.on("GET /api/sessions/s9", session("s9"));
  gateway.on("GET /api/sessions/s7", session("s7"));
  const at = ref("s9");
  const { result, unmount } = await mountComposable(() => useCardJoin(() => at.value, () => true));
  await tick(0);
  result.message.value = "pour s9";
  at.value = "s7";
  await tick(0);
  assert.equal(result.message.value, "");
  result.message.value = "pour s7";
  at.value = "s9";
  await tick(0);
  assert.equal(result.message.value, "pour s9");
  await unmount();
});

test("a send posts to the session's own route, empties its draft alone and reads it again", async () => {
  gateway.on("GET /api/sessions/s9", session("s9"));
  gateway.on("GET /api/sessions/s7", session("s7"));
  gateway.on("POST /api/sessions/s9/messages", { outcome: "delivered" });
  const at = ref("s7");
  const { result, unmount } = await mountComposable(() => useCardJoin(() => at.value, () => true));
  await tick(0);
  result.message.value = "pour s7";
  at.value = "s9";
  await tick(0);
  result.message.value = "bonjour";
  const before = gateway.to("GET /api/sessions/s9").length;
  assert.equal(await result.tell(), true);
  assert.deepEqual(gateway.to("POST /api/sessions/s9/messages")[0]!.body, { text: "bonjour", files: [] });
  assert.equal(result.message.value, "");
  assert.equal(gateway.to("GET /api/sessions/s9").length, before + 1);
  at.value = "s7";
  await tick(0);
  assert.equal(result.message.value, "pour s7");
  await unmount();
});
