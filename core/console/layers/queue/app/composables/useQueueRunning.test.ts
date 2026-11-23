import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, startEach, tick } from "../../../../test/composable.ts";
import type { QueueJob } from "../utils/queue.ts";
import { useQueueRunning } from "./useQueueRunning.ts";

startEach(import.meta.url);

const job = (over: Partial<QueueJob> = {}): QueueJob => ({
  id: 1, owner: "director", owner_name: "director", owner_where: [], command: "pnpm e2e", cwd: "/w", state: "running", requested_at: "2026-11-11T10:00:00Z", started_at: "2026-11-11T10:00:01Z", ended_at: null,
  pid: 4000, returncode: null, timeout_s: 1800, group_key: "", group_share: 0, place: null, held_by: "", lost: false, mem_limit_mib: 0, peak_mib: null, stopped_by: "", ending: "", detached: false, ...over,
});
const ceilings = (paused_at: string | null) => ({ cap: { value: 1 }, paused_at });

test("two jobs running give 2, read without any history", async () => {
  gateway.on("GET /api/queue/jobs", () => [job({ id: 1 }), job({ id: 2 }), job({ id: 3, state: "queued", started_at: null })]);
  gateway.on("GET /api/queue/ceilings", () => ceilings(null));
  const { result, unmount } = await mountComposable(() => useQueueRunning());
  await tick(0);
  assert.equal(result.value, 2);
  assert.deepEqual(gateway.to("GET /api/queue/jobs")[0]?.query, { history: 0 });
  await unmount();
});

test("no job running and no pause give no badge", async () => {
  gateway.on("GET /api/queue/jobs", () => [job({ state: "queued", started_at: null })]);
  gateway.on("GET /api/queue/ceilings", () => ceilings(null));
  const { result, unmount } = await mountComposable(() => useQueueRunning());
  await tick(0);
  assert.equal(result.value, undefined);
  await unmount();
});

test("no job running during the pause give the mark alone, and jobs running give both", async () => {
  let jobs: QueueJob[] = [];
  gateway.on("GET /api/queue/jobs", () => jobs);
  gateway.on("GET /api/queue/ceilings", () => ceilings("2026-11-11T10:00:00Z"));
  const { result, unmount } = await mountComposable(() => useQueueRunning());
  await tick(0);
  assert.deepEqual(result.value, { mark: "file en pause" });
  jobs = [job()];
  await tick(5_000);
  assert.deepEqual(result.value, { count: 1, mark: "file en pause" });
  await unmount();
});
