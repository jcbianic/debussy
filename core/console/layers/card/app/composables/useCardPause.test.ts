import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, settle, startEach } from "../../../../test/composable.ts";
import { useCardPause } from "./useCardPause.ts";

startEach(import.meta.url);

test("a card is put aside with its reason and read again; resuming goes through the gateway too", async () => {
  gateway.on("POST /api/cards/1/pause", {});
  gateway.on("POST /api/cards/1/resume", {});
  let reads = 0;
  const { result, unmount } = await mountComposable(() => useCardPause(ref("1"), async () => { reads++; }));
  assert.equal(await result.pause("  le temps de réfléchir "), true);
  assert.deepEqual(gateway.to("POST /api/cards/1/pause").at(-1)!.body, { reason: "le temps de réfléchir" });
  assert.equal(await result.pause(), true);
  assert.deepEqual(gateway.to("POST /api/cards/1/pause").at(-1)!.body, { reason: "" }, "a reason is optional");
  assert.equal(await result.resume(), true);
  assert.equal(gateway.to("POST /api/cards/1/resume").length, 1);
  assert.equal(reads, 3);
  await settle();
  await unmount();
});

test("a refusal is its why, and reads nothing again", async () => {
  gateway.on("POST /api/cards/1/pause", () => { throw gateway.failure(409, "carte 1 archivée : plus rien ne s'y dépose ni ne s'y décide"); });
  let reads = 0;
  const { result, unmount } = await mountComposable(() => useCardPause(ref("1"), async () => { reads++; }));
  assert.equal(await result.pause(), false);
  assert.match(result.failure.value, /archivée/);
  assert.equal(reads, 0);
  await settle();
  await unmount();
});
