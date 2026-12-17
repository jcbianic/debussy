import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, startEach } from "../../../../test/composable.ts";
import { useInstanceArtifacts } from "./useInstanceArtifacts.ts";

startEach(import.meta.url);

test("the instance's artifacts first are read once, as the page opens", async () => {
  gateway.on("GET /api/instance/artifacts", { first: ["review"], problem: "" });
  const { result, unmount } = await mountComposable(() => useInstanceArtifacts());
  await result.ready;
  assert.deepEqual(result.artifacts.value, { first: ["review"], problem: "" });
  assert.equal(gateway.to("GET /api/instance/artifacts").length, 1);
  await unmount();
});
