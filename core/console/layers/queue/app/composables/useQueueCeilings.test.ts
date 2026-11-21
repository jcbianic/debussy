import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, startEach, tick } from "../../../../test/composable.ts";
import type { QueueCeilings } from "../utils/queue.ts";
import { useQueueCeilings } from "./useQueueCeilings.ts";

startEach(import.meta.url);

const ceilings = (over: Partial<QueueCeilings> = {}): QueueCeilings => ({
  cap: 1, cap_source: "default", cap_min: 1, cap_max: 8, timeout_s: 1800, timeout_source: "default", timeout_min: 60, timeout_max: 86400, hold_at: "bad", hold_at_source: "default", mem_mib: 4096, mem_source: "default", mem_min_mib: 64, mem_max_mib: 1048576, paused_at: null, ...over,
});

test("the ceilings are read, and read again every half minute", async () => {
  let now = ceilings();
  gateway.on("GET /api/queue/ceilings", () => now);
  const { result, unmount } = await mountComposable(() => useQueueCeilings());
  await tick(0);
  assert.equal(result.ceilings.value?.cap, 1);
  now = ceilings({ cap: 2, cap_source: "ledger" });
  await tick(30_000);
  assert.equal(result.ceilings.value?.cap, 2);
  await unmount();
});

test("a ceiling set is kept as the gateway answers it, and the sending is what the gateway was given", async () => {
  gateway.on("GET /api/queue/ceilings", () => ceilings());
  gateway.on("PUT /api/queue/ceilings", (c: { body?: { cap?: number } }) => ceilings({ cap: c.body?.cap ?? 1, cap_source: "ledger" }));
  const { result, unmount } = await mountComposable(() => useQueueCeilings());
  await tick(0);
  assert.equal(await result.set({ cap: 3 }), true);
  assert.deepEqual(gateway.to("PUT /api/queue/ceilings")[0]?.body, { cap: 3 });
  assert.deepEqual([result.ceilings.value?.cap, result.ceilings.value?.cap_source], [3, "ledger"]);
  await unmount();
});

test("handing a ceiling back names it, and a refusal is shown with the ceilings as they were", async () => {
  gateway.on("GET /api/queue/ceilings", () => ceilings({ cap: 3, cap_source: "ledger" }));
  gateway.on("PUT /api/queue/ceilings", (c: { body?: { reset?: string[] } }) => {
    if (c.body?.reset) return ceilings();
    throw gateway.failure(422, "le plafond de la file va de 1 à 8, pas 9");
  });
  const { result, unmount } = await mountComposable(() => useQueueCeilings());
  await tick(0);
  assert.equal(await result.set({ cap: 9 }), false);
  assert.match(result.failure.value, /va de 1 à 8/);
  assert.equal(result.ceilings.value?.cap, 3);
  assert.equal(await result.reset(["cap"]), true);
  assert.deepEqual(gateway.to("PUT /api/queue/ceilings")[1]?.body, { reset: ["cap"] });
  assert.equal(result.ceilings.value?.cap_source, "default");
  await unmount();
});

test("pausing and resuming keep the ceilings as the gateway answers them, and a refusal is shown", async () => {
  gateway.on("GET /api/queue/ceilings", () => ceilings());
  gateway.on("POST /api/queue/pause", () => ceilings({ paused_at: "2026-11-21T10:00:00Z" }));
  const { result, unmount } = await mountComposable(() => useQueueCeilings());
  await tick(0);
  assert.equal(await result.pause(), true);
  assert.equal(result.ceilings.value?.paused_at, "2026-11-21T10:00:00Z");
  gateway.on("POST /api/queue/resume", () => ceilings());
  assert.equal(await result.resume(), true);
  assert.equal(result.ceilings.value?.paused_at, null);
  gateway.on("POST /api/queue/pause", () => { throw gateway.failure(403, "seul le Directeur met la file en pause"); });
  assert.equal(await result.pause(), false);
  assert.match(result.failure.value, /seul le Directeur/);
  assert.equal(result.ceilings.value?.paused_at, null);
  await unmount();
});
