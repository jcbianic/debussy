import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, settle, startEach } from "../../../../test/composable.ts";
import { useSessionThread } from "./useSessionThread.ts";

startEach(import.meta.url);

const detail = (status = "done") => ({ session: { id: "s1", name: "alpha", status, owner: "", harness: "claude" }, runs: [], messages: [] });

test("nothing is read until a thread is shown; showing one opens the panel on it and reads its session once", async () => {
  gateway.on("GET /api/sessions/s1", detail());
  const { result, unmount } = await mountComposable(() => useSessionThread());
  await settle();
  assert.equal(result.open.value, false);
  assert.equal(gateway.to("GET /api/sessions/s1").length, 0);
  result.show({ session: "s1", title: "Découper les PR" });
  await settle();
  assert.equal(result.open.value, true);
  assert.equal(result.title.value, "Découper les PR");
  assert.equal(result.session.value, "s1");
  assert.equal(gateway.to("GET /api/sessions/s1").length, 1);
  assert.ok(result.chat.value, "the conversation is drawn from what was read");
  await unmount();
});

test("closing the panel lets go of the session; showing another one reads that one", async () => {
  gateway.on("GET /api/sessions/s1", detail());
  gateway.on("GET /api/sessions/s2", { ...detail(), session: { ...detail().session, id: "s2" } });
  const { result, unmount } = await mountComposable(() => useSessionThread());
  result.show({ session: "s1", title: "Un" });
  await settle();
  result.close();
  assert.equal(result.open.value, false);
  result.show({ session: "s2", title: "Deux" });
  await settle();
  assert.equal(gateway.to("GET /api/sessions/s2").length, 1);
  assert.equal(result.title.value, "Deux");
  await unmount();
});

test("a session that cannot be read says so and draws no chat", async () => {
  gateway.on("GET /api/sessions/s1", () => { throw Object.assign(new Error("gone"), { statusCode: 404 }); });
  const { result, unmount } = await mountComposable(() => useSessionThread());
  result.show({ session: "s1", title: "Un" });
  await settle();
  assert.ok(result.error.value);
  assert.equal(result.chat.value, null);
  await unmount();
});
