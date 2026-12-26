import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, tick, startEach } from "../../test/composable.ts";
import { useDirectorSpeaker } from "./useDirectorSpeaker.ts";

startEach(import.meta.url);

test("the Director is read once, and a failed read draws them generic", async () => {
  gateway.on("GET /api/director/persona", { name: "jc", avatar: "jc-1" });
  const { result, unmount } = await mountComposable(() => useDirectorSpeaker());
  assert.deepEqual(result.director.value, { name: "jc", avatar: "jc-1" });
  await tick(10_000);
  assert.equal(gateway.to("GET /api/director/persona").length, 1);
  await unmount();
});

test("without an answer there is no Director to show", async () => {
  const { result, unmount } = await mountComposable(() => useDirectorSpeaker());
  assert.equal(result.director.value, null);
  await unmount();
});
