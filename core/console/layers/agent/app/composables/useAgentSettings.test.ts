import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, startEach } from "../../../../test/composable.ts";
import { useAgentSettings } from "./useAgentSettings.ts";

startEach(import.meta.url);

test("a click is sent as a PATCH of the field alone, the page is read again and the save is counted", async () => {
  gateway.on("PATCH /api/agents/lead", () => ({ id: "lead" }));
  let read = 0;
  const { result, unmount } = await mountComposable(() => useAgentSettings(ref("lead"), async () => { read++; }));
  assert.equal(result.saved.value, 0);
  assert.equal(await result.save({ model: "opus" }), true);
  assert.deepEqual(gateway.to("PATCH /api/agents/lead")[0]!.body, { model: "opus" });
  assert.equal(read, 1);
  assert.equal(result.saved.value, 1);
  await unmount();
});

test("the default is sent as an empty value, which removes the key", async () => {
  gateway.on("PATCH /api/agents/lead", () => ({ id: "lead" }));
  const { result, unmount } = await mountComposable(() => useAgentSettings(ref("lead"), async () => {}));
  await result.save({ effort: "" });
  assert.deepEqual(gateway.to("PATCH /api/agents/lead")[0]!.body, { effort: "" });
  await unmount();
});

test("a refusal of the brick is kept in failure as it said it; nothing is read again nor counted saved", async () => {
  gateway.on("PATCH /api/agents/lead", () => { throw gateway.failure(422, "éditez-le à la main"); });
  let read = 0;
  const { result, unmount } = await mountComposable(() => useAgentSettings(ref("lead"), async () => { read++; }));
  assert.equal(await result.save({ model: "opus" }), false);
  assert.match(result.failure.value, /éditez-le à la main/);
  assert.equal(read, 0);
  assert.equal(result.saved.value, 0);
  await unmount();
});
