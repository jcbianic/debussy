import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, startEach } from "../../../../test/composable.ts";
import { useInstanceAvatar } from "./useInstanceAvatar.ts";

startEach(import.meta.url);

test("the Director's image is sent then removed: the persona follows what the gateway answers, a failure is kept", async () => {
  gateway.on("GET /api/director/persona", { name: "jc", has_avatar: false });
  const { result, unmount } = await mountComposable(() => useInstanceAvatar());
  assert.deepEqual(result.persona.value, { name: "jc", has_avatar: false });

  gateway.on("PUT /api/director/avatar", { name: "jc", has_avatar: true });
  assert.equal(await result.send(new Blob(["x"], { type: "image/png" })), true);
  assert.deepEqual(result.persona.value, { name: "jc", has_avatar: true });
  assert.equal(result.stamp.value, 1);

  gateway.on("DELETE /api/director/avatar", { name: "jc", has_avatar: false });
  assert.equal(await result.remove(), true);
  assert.equal(result.persona.value?.has_avatar, false);
  assert.equal(result.stamp.value, 2);

  gateway.on("PUT /api/director/avatar", () => { throw gateway.failure(422, "image invalide"); });
  assert.equal(await result.send(new Blob(["x"], { type: "image/gif" })), false);
  assert.match(result.sendFailure.value, /image invalide/);
  await unmount();
});
