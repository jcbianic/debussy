import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, startEach, tick } from "../../../../test/composable.ts";
import type { QueueJob } from "../utils/queue.ts";
import { useQueueOutput } from "./useQueueOutput.ts";

startEach(import.meta.url);

const job = (over: Partial<QueueJob> = {}): QueueJob => ({
  id: 1, owner: "director", owner_name: "director", owner_where: [], command: "x", cwd: "/w", state: "running", requested_at: "2026-11-11T10:00:00Z", started_at: "2026-11-11T10:00:01Z", ended_at: null,
  pid: 4000, returncode: null, timeout_s: 1800, group_key: "", group_share: 0, place: null, held_by: "", lost: false, mem_limit_mib: 0, peak_mib: null, stopped_by: "", ...over,
});

test("the output of the chosen job is read, then only what is new, from where it stopped", async () => {
  let said = "one\n";
  gateway.on("GET /api/queue/jobs/1/output", (c: { query?: Record<string, unknown> }) => ({ text: said.slice(Number(c.query?.offset)), offset: said.length }));
  const chosen = ref<QueueJob | undefined>(job());
  const { result, unmount } = await mountComposable(() => useQueueOutput(chosen));
  await tick(0);
  assert.equal(result.text.value, "one\n");
  said = "one\ntwo\n";
  await tick(5_000);  // it runs: read again
  assert.equal(result.text.value, "one\ntwo\n");
  assert.deepEqual(gateway.to("GET /api/queue/jobs/1/output").map((c) => c.query?.offset), [0, 4]);
  await unmount();
});

test("a job that does not run is not read again on a tick, but its end brings the last lines", async () => {
  let said = "one\n";
  gateway.on("GET /api/queue/jobs/1/output", (c: { query?: Record<string, unknown> }) => ({ text: said.slice(Number(c.query?.offset)), offset: said.length }));
  const chosen = ref<QueueJob | undefined>(job());
  const { result, unmount } = await mountComposable(() => useQueueOutput(chosen));
  await tick(0);
  said = "one\nbye\n";
  chosen.value = job({ state: "done", returncode: 0 });  // the state changed: read once, for the end
  await tick(0);
  assert.equal(result.text.value, "one\nbye\n");
  const reads = gateway.to("GET /api/queue/jobs/1/output").length;
  await tick(30_000);
  assert.equal(gateway.to("GET /api/queue/jobs/1/output").length, reads);  // at rest
  await unmount();
});

test("another job chosen starts its own output over, and no job chosen shows nothing", async () => {
  gateway.on("GET /api/queue/jobs/1/output", () => ({ text: "A", offset: 1 }));
  gateway.on("GET /api/queue/jobs/2/output", () => ({ text: "B", offset: 1 }));
  const chosen = ref<QueueJob | undefined>(job());
  const { result, unmount } = await mountComposable(() => useQueueOutput(chosen));
  await tick(0);
  chosen.value = job({ id: 2 });
  await tick(0);
  assert.equal(result.text.value, "B");
  chosen.value = undefined;
  await tick(0);
  assert.equal(result.text.value, "");
  await unmount();
});

test("an output that cannot be read leaves what was read", async () => {
  const chosen = ref<QueueJob | undefined>(job());
  const { result, unmount } = await mountComposable(() => useQueueOutput(chosen));
  await tick(0);
  assert.equal(result.text.value, "");
  assert.ok(result.failed.value);
  await unmount();
});

test("another job chosen whose state is not the last one's reads its output once, though the id and the state change in the same tick", async () => {
  const said = "hi\n";
  gateway.on("GET /api/queue/jobs/1/output", () => ({ text: "A", offset: 1 }));
  gateway.on("GET /api/queue/jobs/6/output", (c: { query?: Record<string, unknown> }) => ({ text: said.slice(Number(c.query?.offset)), offset: said.length }));
  const chosen = ref<QueueJob | undefined>(job());  // job 1 runs
  const { result, unmount } = await mountComposable(() => useQueueOutput(chosen));
  await tick(0);
  chosen.value = job({ id: 6, state: "done", returncode: 0 });  // the id and the state both change: two watchers fire together
  await tick(0);
  assert.equal(result.text.value, "hi\n");  // not "hi\nhi\n"
  await unmount();
});
