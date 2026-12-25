import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, startEach, tick } from "../../../../test/composable.ts";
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

test("a tab asks for the Director's image at an address it has never used: the one it drew first may have been changed elsewhere, or here twice", async () => {
  gateway.on("GET /api/director/persona", { name: "jc", has_avatar: true });
  gateway.on("PUT /api/director/avatar", { name: "jc", has_avatar: true });
  await tick(1000);
  const stamps: number[] = [];
  for (let visit = 0; visit < 2; visit++) {
    const { result, unmount } = await mountComposable(() => useInstanceAvatar());
    stamps.push(result.stamp.value);
    await result.send(new Blob(["x"], { type: "image/png" }));
    stamps.push(result.stamp.value);
    await unmount();
    await tick(1000);
  }
  assert.deepEqual(stamps, [1000, 1001, 1001, 1002]);
});
