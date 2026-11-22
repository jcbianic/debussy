import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, startEach, tick } from "../../../../test/composable.ts";
import type { QueueJob } from "../utils/queue.ts";
import { useQueueJobs } from "./useQueueJobs.ts";

startEach(import.meta.url);

const job = (over: Partial<QueueJob> = {}): QueueJob => ({
  id: 1, owner: "director", owner_name: "director", owner_where: [], command: "pnpm e2e", cwd: "/w", state: "running", requested_at: "2026-11-11T10:00:00Z", started_at: "2026-11-11T10:00:01Z", ended_at: null,
  pid: 4000, returncode: null, timeout_s: 1800, group_key: "", group_share: 0, place: null, held_by: "", lost: false, mem_limit_mib: 0, peak_mib: null, stopped_by: "", ending: "", detached: false, ...over,
});

test("the jobs are read with the history bounded by the gateway, and again every few seconds", async () => {
  let jobs = [job()];
  gateway.on("GET /api/queue/jobs", () => jobs);
  const { result, unmount } = await mountComposable(() => useQueueJobs());
  await tick(0);
  assert.deepEqual(gateway.to("GET /api/queue/jobs")[0]?.query, { history: 20 });
  assert.equal(result.jobs.value?.[0]?.state, "running");
  jobs = [job({ state: "done", returncode: 0, ended_at: "2026-11-11T10:05:00Z" })];
  await tick(5_000);
  assert.equal(result.jobs.value?.[0]?.state, "done");
  await unmount();
});

test("an answer that says the same leaves the jobs as they are, so that nothing is drawn again", async () => {
  gateway.on("GET /api/queue/jobs", () => [job()]);
  const { result, unmount } = await mountComposable(() => useQueueJobs());
  await tick(0);
  const first = result.jobs.value;
  await tick(5_000);
  assert.equal(result.jobs.value, first);
  await unmount();
});

test("a job cancelled is read again at once, and the refusal of the gateway is shown", async () => {
  let state: QueueJob["state"] = "running";
  gateway.on("GET /api/queue/jobs", () => [job({ state })]);
  gateway.on("POST /api/queue/jobs/1/cancel", () => { state = "cancelled"; return job({ state }); });
  const { result, unmount } = await mountComposable(() => useQueueJobs());
  await tick(0);
  assert.equal(await result.cancel(1), true);
  assert.equal(result.jobs.value?.[0]?.state, "cancelled");
  gateway.on("POST /api/queue/jobs/1/cancel", () => { throw gateway.failure(409, "le job 1 est déjà terminé"); });
  assert.equal(await result.cancel(1), false);
  assert.match(result.failure.value, /déjà terminé/);
  await unmount();
});

test("the gateway not answering is an error, not an empty line", async () => {
  const { result, unmount } = await mountComposable(() => useQueueJobs());
  await tick(0);
  assert.ok(result.error.value);
  await unmount();
});
