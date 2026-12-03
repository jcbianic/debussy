import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, startEach } from "../../../../test/composable.ts";
import { useInstanceCurtain } from "./useInstanceCurtain.ts";

startEach(import.meta.url);

test("the scene is read once the page is mounted, and once only", async () => {
  gateway.on("GET /api/instance/curtain", { file: "curtain.svg", scene: "<svg/>\n", layers: 1, bytes: 7 });
  const { result, unmount } = await mountComposable(() => useInstanceCurtain());
  assert.equal(result.scene.value, "<svg/>\n");
  assert.equal(gateway.to("GET /api/instance/curtain").length, 1);
  await unmount();
});

test("no scene declared: null (the lake); refused (422): null; unreachable: undefined (the kept one stays)", async () => {
  gateway.on("GET /api/instance/curtain", { file: null, scene: null, layers: 0, bytes: 0 });
  let host = await mountComposable(() => useInstanceCurtain());
  assert.equal(host.result.scene.value, null);
  await host.unmount();
  gateway.on("GET /api/instance/curtain", () => { throw gateway.failure(422, "ligne 1", "BAD_CURTAIN"); });
  host = await mountComposable(() => useInstanceCurtain());
  assert.equal(host.result.scene.value, null);
  await host.unmount();
  gateway.on("GET /api/instance/curtain", () => { throw gateway.failure(503, "bad gateway"); });
  host = await mountComposable(() => useInstanceCurtain());
  assert.equal(host.result.scene.value, undefined);
  await host.unmount();
});
