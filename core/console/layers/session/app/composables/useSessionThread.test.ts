import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, settle, shallowRef, startEach } from "../../../../test/composable.ts";
import { useSessionThread } from "./useSessionThread.ts";

startEach(import.meta.url);

const detail = (id = "s1", status = "done") => ({ session: { id, name: "alpha", status, owner: "", harness: "claude" }, runs: [], messages: [] });

test("nothing is read on an empty session; a session given is read once, and drawn", async () => {
  gateway.on("GET /api/sessions/s1", detail());
  const session = shallowRef("");
  const { result, unmount } = await mountComposable(() => useSessionThread(() => session.value));
  await settle();
  assert.equal(gateway.to("GET /api/sessions/s1").length, 0);
  assert.equal(result.chat.value, null);
  session.value = "s1";
  await settle();
  assert.equal(gateway.to("GET /api/sessions/s1").length, 1);
  assert.ok(result.chat.value, "the conversation is drawn from what was read");
  await unmount();
});

test("the session changing reads the next one", async () => {
  gateway.on("GET /api/sessions/s1", detail());
  gateway.on("GET /api/sessions/s2", detail("s2"));
  const session = shallowRef("s1");
  const { unmount } = await mountComposable(() => useSessionThread(() => session.value));
  await settle();
  session.value = "s2";
  await settle();
  assert.equal(gateway.to("GET /api/sessions/s2").length, 1);
  await unmount();
});

test("a session that cannot be read says so and draws no chat", async () => {
  gateway.on("GET /api/sessions/s1", () => { throw Object.assign(new Error("gone"), { statusCode: 404 }); });
  const { result, unmount } = await mountComposable(() => useSessionThread(() => "s1"));
  await settle();
  assert.ok(result.error.value);
  assert.equal(result.chat.value, null);
  await unmount();
});
