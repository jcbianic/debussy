import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, settle, tick, startEach } from "../../../../test/composable.ts";
import { ref } from "vue";
import { useInstanceConversations, useInstanceConversationsAwaiting } from "./useInstanceConversations.ts";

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

test("the conversations are read on the Home alone, at the page's pace, and those that wait counted everywhere, at the shell's", async () => {
  gateway.on("GET /api/instance/conversations", { conversations: [] });
  gateway.on("GET /api/instance/conversations/counts", { director: 2 });
  const home = ref(false);
  const { result, unmount } = await mountComposable(() => ({ ...useInstanceConversations(() => home.value), awaiting: useInstanceConversationsAwaiting() }));
  const reads = () => ["", "/counts"].map((of) => gateway.to(`GET /api/instance/conversations${of}`).length);
  await tick(9000);
  assert.deepEqual([reads(), result.awaiting.value], [[0, 1], 2]);
  await tick(1000);
  assert.deepEqual(reads(), [0, 2]);
  home.value = true;
  await tick(0);
  assert.deepEqual(reads(), [1, 2], "the Home reads them as it comes");
  await tick(2000);
  assert.deepEqual(reads(), [2, 2]);
  await unmount();
});

test("how many wait for the Director is unsaid until it is read: never none", async () => {
  let answer = (_: unknown) => {};
  gateway.on("GET /api/instance/conversations/counts", () => new Promise((said) => { answer = said; }));
  const { result, unmount } = await mountComposable(() => ({ awaiting: useInstanceConversationsAwaiting() }));
  assert.equal(result.awaiting.value, undefined);
  answer({ director: 0 });
  await settle();
  assert.equal(result.awaiting.value, 0);
  await unmount();
});
