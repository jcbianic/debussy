import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, settle, startEach } from "../../../../test/composable.ts";
import { useCardRelief } from "./useCardRelief.ts";

startEach(import.meta.url);

test("the orchestrator is relieved with its reason, and the card is read again", async () => {
  gateway.on("POST /api/cards/1/relieve", { outcome: "started", session: "s2", name: "card-1" });
  let reads = 0;
  const { result, unmount } = await mountComposable(() => useCardRelief(ref("1"), async () => { reads++; }));
  assert.equal(await result.relieve("  une version plus claire "), true);
  assert.deepEqual(gateway.to("POST /api/cards/1/relieve").at(-1)!.body, { reason: "une version plus claire" });
  assert.equal(reads, 1);
  await settle();
  await unmount();
});

test("a refusal is its why, and reads nothing again", async () => {
  gateway.on("POST /api/cards/1/relieve", () => { throw gateway.failure(409, "carte 1 : son orchestrateur ou une de ses délégations travaille, arrête d'abord le run"); });
  let reads = 0;
  const { result, unmount } = await mountComposable(() => useCardRelief(ref("1"), async () => { reads++; }));
  assert.equal(await result.relieve("x"), false);
  assert.match(result.failure.value, /travaille/);
  assert.equal(reads, 0);
  await settle();
  await unmount();
});
