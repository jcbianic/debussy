import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, startEach, tick } from "../../../../test/composable.ts";
import type { QueueJob } from "../utils/queue.ts";
import { useQueueWaiting } from "./useQueueWaiting.ts";

startEach(import.meta.url);

const job = (over: Partial<QueueJob> = {}): QueueJob => ({
  id: 1, owner: "director", owner_name: "director", owner_where: [], command: "pnpm e2e", cwd: "/w", state: "running", requested_at: "2026-11-11T10:00:00Z", started_at: "2026-11-11T10:00:01Z", ended_at: null,
  pid: 4000, returncode: null, timeout_s: 1800, group_key: "", group_share: 0, place: null, held_by: "", lost: false, mem_limit_mib: 0, peak_mib: null, stopped_by: "", ending: "", detached: false, ...over,
});
const ceilings = (paused_at: string | null) => ({ cap: { value: 1 }, paused_at });

test("two jobs waiting give 2, one that runs does not count, read without any history", async () => {
  gateway.on("GET /api/queue/jobs", () => [job({ id: 1 }), job({ id: 2, state: "queued", started_at: null }), job({ id: 3, state: "queued", started_at: null })]);
  gateway.on("GET /api/queue/ceilings", () => ceilings(null));
  const { result, unmount } = await mountComposable(() => useQueueWaiting());
  await tick(0);
  assert.deepEqual(result.value, { count: 2, title: "2 jobs en attente" });
  assert.deepEqual(gateway.to("GET /api/queue/jobs")[0]?.query, { history: 0 });
  await unmount();
});

test("where its badge is not shown, neither the jobs nor the pause are asked, until it is", async () => {
  gateway.on("GET /api/queue/jobs", () => [job({ state: "queued", started_at: null })]);
  gateway.on("GET /api/queue/ceilings", () => ceilings("2026-11-11T10:00:00Z"));
  const shown = ref(false);
  const { result, unmount } = await mountComposable(() => useQueueWaiting(() => shown.value));
  await tick(60_000);
  assert.deepEqual([result.value, gateway.to("GET /api/queue/jobs").length, gateway.to("GET /api/queue/ceilings").length], [undefined, 0, 0]);
  shown.value = true;
  await tick(0);
  assert.deepEqual(result.value, { count: 1, title: "1 job en attente", mark: "file en pause" });
  await unmount();
});

test("no job waiting and no pause give no badge", async () => {
  gateway.on("GET /api/queue/jobs", () => [job()]);
  gateway.on("GET /api/queue/ceilings", () => ceilings(null));
  const { result, unmount } = await mountComposable(() => useQueueWaiting());
  await tick(0);
  assert.equal(result.value, undefined);
  await unmount();
});

test("no job waiting during the pause gives the mark alone, and a job waiting gives both", async () => {
  let jobs: QueueJob[] = [];
  gateway.on("GET /api/queue/jobs", () => jobs);
  gateway.on("GET /api/queue/ceilings", () => ceilings("2026-11-11T10:00:00Z"));
  const { result, unmount } = await mountComposable(() => useQueueWaiting());
  await tick(0);
  assert.deepEqual(result.value, { mark: "file en pause" });
  jobs = [job({ state: "queued", started_at: null })];
  await tick(5_000);
  assert.deepEqual(result.value, { count: 1, title: "1 job en attente", mark: "file en pause" });
  await unmount();
});
