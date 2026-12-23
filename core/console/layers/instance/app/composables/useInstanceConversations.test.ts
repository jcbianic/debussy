import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, settle, tick, startEach } from "../../../../test/composable.ts";
import { ref } from "vue";
import { useInstanceConversations } from "./useInstanceConversations.ts";

startEach(import.meta.url);

const conv = (key: string) => ({ kind: "talk", board: "", board_name: "", about: "", about_name: "", assignment: { key, hand: { who: "director", since: "2026-11-27T10:00:00Z", said: "" } } });

test("the instance's conversations are read in one call and given as a list", async () => {
  gateway.on("GET /api/instance/conversations", { conversations: [conv("assignment:a"), conv("assignment:b")], direct: [{ id: "s1" }] });
  const { result, unmount } = await mountComposable(() => useInstanceConversations());
  await settle();
  assert.deepEqual(result.conversations.value?.map((c) => c.assignment.key), ["assignment:a", "assignment:b"]);
  assert.deepEqual(result.direct.value?.map((s) => s.id), ["s1"], "the Director's direct sessions come with them (UX 7)");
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

test("the conversations are read at the shell's pace, and at the page's on the Home", async () => {
  gateway.on("GET /api/instance/conversations", { conversations: [] });
  const home = ref(false);
  const { unmount } = await mountComposable(() => useInstanceConversations(() => home.value));
  const reads = () => gateway.to("GET /api/instance/conversations").length;
  await tick(9000);
  assert.equal(reads(), 1);
  await tick(1000);
  assert.equal(reads(), 2);
  home.value = true;
  await tick(0);
  assert.equal(reads(), 3, "the Home reads them as it comes");
  await tick(2000);
  assert.equal(reads(), 4);
  await unmount();
});
