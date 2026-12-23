import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, settle, startEach } from "../../../../test/composable.ts";
import { useAccountQuota } from "./useAccountQuota.ts";

startEach(import.meta.url);

const AT_REST = { percent: 40, closed: null };

test("a quota not read yet is told from one that cannot be read: none either way, `read` once the gateway answered or failed to", async () => {
  let answer = (_: unknown) => { /* once asked */ };
  gateway.on("GET /api/account/quota", () => new Promise((ok) => { answer = ok; }));
  const slow = await mountComposable(() => useAccountQuota());
  assert.deepEqual([slow.result.quota.value, slow.result.read.value], [null, false]);
  answer(AT_REST);
  await settle();
  assert.deepEqual([slow.result.quota.value, slow.result.read.value], [AT_REST, true]);
  await slow.unmount();
  gateway.on("GET /api/account/quota", () => { throw gateway.failure(502, "injoignable"); });
  const down = await mountComposable(() => useAccountQuota({ harness: "vibe" }));
  assert.deepEqual([down.result.quota.value, down.result.read.value], [null, true]);
  await down.unmount();
});
