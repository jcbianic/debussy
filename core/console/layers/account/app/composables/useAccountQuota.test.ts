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

test("a look has the probe read again a quota that is not fresh, and asks nothing for one that is", async () => {
  const [stale, fresh] = [{ ...AT_REST, fresh: false }, { ...AT_REST, fresh: true }];
  gateway.on("POST /api/account/quota/probe", fresh);
  gateway.on("GET /api/account/quota", fresh);
  const looked = await mountComposable(() => useAccountQuota({ look: true }));
  assert.deepEqual([looked.result.quota.value, gateway.to("POST /api/account/quota/probe").length], [fresh, 0]);
  await looked.unmount();
  gateway.on("GET /api/account/quota", stale);
  const probed = await mountComposable(() => useAccountQuota({ look: true, harness: "vibe" }));
  assert.deepEqual([probed.result.quota.value, gateway.to("POST /api/account/quota/probe").map((c) => c.body)], [fresh, [{ force: false }]]);
  await probed.unmount();
});
