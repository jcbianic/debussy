import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, tick, startEach } from "../../../../test/composable.ts";
import { useInstanceRepository } from "./useInstanceRepository.ts";

startEach(import.meta.url);

const at = (behind: number) => ({ state: "tracked", behind, ahead: 0, gap: behind ? "behind" : "" });

test("343:C2 it is read every minute under one shared key, and a check now asks fresh", async () => {
  gateway.on("GET /api/instance/repository", at(1));
  const a = await mountComposable(() => useInstanceRepository());
  const b = await mountComposable(() => useInstanceRepository());   // the pill and the rail: one timer
  assert.equal((a.result.repository.value as { behind: number }).behind, 1);
  const first = gateway.to("GET /api/instance/repository").length;

  gateway.on("GET /api/instance/repository", at(0));
  await tick(60_000);
  assert.equal(gateway.to("GET /api/instance/repository").length, first + 1, "one read for both users");
  assert.equal((b.result.repository.value as { behind: number }).behind, 0);

  gateway.on("GET /api/instance/repository", at(2));
  assert.equal(await a.result.check(), true);
  assert.deepEqual(gateway.to("GET /api/instance/repository").at(-1)!.query, { fresh: true });
  assert.equal((a.result.repository.value as { behind: number }).behind, 2);
  await a.unmount(); await b.unmount();
});

test("an unreachable gateway shows nothing", async () => {
  gateway.on("GET /api/instance/repository", () => { throw gateway.failure(502, "down"); });
  const { result, unmount } = await mountComposable(() => useInstanceRepository());
  assert.equal(result.repository.value, null);
  await unmount();
});
