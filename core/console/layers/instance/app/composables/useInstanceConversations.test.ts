import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, settle, startEach } from "../../../../test/composable.ts";
import { useInstanceConversations } from "./useInstanceConversations.ts";

startEach(import.meta.url);

const conv = (key: string) => ({ kind: "talk", board: "", board_name: "", about: "", about_name: "", assignment: { key, hand: { who: "director", since: "2026-11-27T10:00:00Z", said: "" } } });

test("the instance's conversations are read in one call and given as a list", async () => {
  gateway.on("GET /api/instance/conversations", { conversations: [conv("assignment:a"), conv("assignment:b")] });
  const { result, unmount } = await mountComposable(() => useInstanceConversations());
  await settle();
  assert.deepEqual(result.conversations.value?.map((c) => c.assignment.key), ["assignment:a", "assignment:b"]);
  assert.ok(!result.error.value);
  assert.equal(gateway.to("GET /api/instance/conversations").length, 1);
  await unmount();
});

test("a read that failed sets the error and leaves no list, so that nothing reads as « no conversation »", async () => {
  gateway.on("GET /api/instance/conversations", () => { throw Object.assign(new Error("boom"), { statusCode: 500 }); });
  const { result, unmount } = await mountComposable(() => useInstanceConversations());
  await settle();
  assert.ok(result.error.value);
  assert.equal(result.conversations.value, undefined);
  await unmount();
});
