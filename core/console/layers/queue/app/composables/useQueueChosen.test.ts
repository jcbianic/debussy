import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, nuxt, startEach, tick } from "../../../../test/composable.ts";
import type { QueueJob } from "../utils/queue.ts";
import { useQueueChosen } from "./useQueueChosen.ts";

startEach(import.meta.url);

const job = (id: number, over: Partial<QueueJob> = {}): QueueJob => ({
  id, owner: "director", owner_name: "Directeur", owner_where: [], command: `make ${id}`, cwd: "/w", state: "done", requested_at: "2026-11-11T10:00:00Z", started_at: "2026-11-11T10:00:01Z", ended_at: "2026-11-11T10:00:09Z",
  pid: null, returncode: 0, timeout_s: 1800, group_key: "", group_share: 0, place: null, held_by: "", lost: false, mem_limit_mib: 0, peak_mib: null, stopped_by: "", ending: "", detached: false, ...over,
});

test("nothing is chosen until the address says so, and the job of the address is the one the list holds", async () => {
  const jobs = ref<QueueJob[] | undefined>([job(1), job(2)]);
  const { result, unmount } = await mountComposable(() => useQueueChosen(jobs));
  assert.equal(result.id.value, null);
  assert.equal(result.job.value, undefined);
  nuxt.route.query = { job: "2" };
  await tick(0);
  assert.equal((result.job.value as QueueJob | undefined)?.id, 2);
  assert.equal(gateway.calls.length, 0);  // it is in the list: nothing to read
  await unmount();
});

test("choosing a job puts it in the address, and choosing it again, or closing, takes it out", async () => {
  const jobs = ref<QueueJob[] | undefined>([job(1)]);
  const { result, unmount } = await mountComposable(() => useQueueChosen(jobs));
  await result.choose(1);
  assert.equal(nuxt.route.query.job, "1");
  await result.choose(1);
  assert.equal(nuxt.route.query.job, undefined);
  await result.choose(1);
  await result.close();
  assert.equal(nuxt.route.query.job, undefined);
  await unmount();
});

test("a job older than the list is read once by its number, and never polled", async () => {
  gateway.on("GET /api/queue/jobs/9", job(9));
  nuxt.route.query = { job: "9" };
  const jobs = ref<QueueJob[] | undefined>([job(1)]);
  const { result, unmount } = await mountComposable(() => useQueueChosen(jobs));
  await tick(0);
  assert.equal(result.job.value?.id, 9);
  await tick(30_000);
  assert.equal(gateway.to("GET /api/queue/jobs/9").length, 1);
  await unmount();
});

test("a number that is no job leaves the panel closed, and says nothing is there", async () => {
  nuxt.route.query = { job: "77" };
  const jobs = ref<QueueJob[] | undefined>([]);
  const { result, unmount } = await mountComposable(() => useQueueChosen(jobs));
  await tick(0);
  assert.equal(result.job.value, undefined);
  assert.equal(result.missing.value, true);
  await unmount();
});
