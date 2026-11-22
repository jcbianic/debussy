import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, startEach, tick } from "../../../../test/composable.ts";
import type { QueueJob } from "../utils/queue.ts";
import { useQueueOutput } from "./useQueueOutput.ts";

startEach(import.meta.url);

const job = (over: Partial<QueueJob> = {}): QueueJob => ({
  id: 1, owner: "director", owner_name: "director", owner_where: [], command: "x", cwd: "/w", state: "running", requested_at: "2026-11-11T10:00:00Z", started_at: "2026-11-11T10:00:01Z", ended_at: null,
  pid: 4000, returncode: null, timeout_s: 1800, group_key: "", group_share: 0, place: null, held_by: "", lost: false, mem_limit_mib: 0, peak_mib: null, stopped_by: "", ending: "", detached: false, ...over,
});

test("the output of the chosen job is read, then only what is new, from where it stopped", async () => {
  let said = "one\n";
  gateway.on("GET /api/queue/jobs/1/output", (c: { query?: Record<string, unknown> }) => ({ text: said.slice(Number(c.query?.offset ?? 0)), offset: said.length, start: Number(c.query?.offset ?? 0), size: said.length }));
  const chosen = ref<QueueJob | undefined>(job());
  const { result, unmount } = await mountComposable(() => useQueueOutput(chosen));
  await tick(0);
  assert.equal(result.text.value, "one\n");
  said = "one\ntwo\n";
  await tick(2_000);  // it runs: read again, every 2 s
  assert.equal(result.text.value, "one\ntwo\n");
  assert.deepEqual(gateway.to("GET /api/queue/jobs/1/output").map((c) => c.query?.offset), [undefined, 4]);  // the first read takes the end: no offset
  await unmount();
});

test("a job that does not run is not read again on a tick, but its end brings the last lines", async () => {
  let said = "one\n";
  gateway.on("GET /api/queue/jobs/1/output", (c: { query?: Record<string, unknown> }) => ({ text: said.slice(Number(c.query?.offset ?? 0)), offset: said.length, start: Number(c.query?.offset ?? 0), size: said.length }));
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
  gateway.on("GET /api/queue/jobs/1/output", () => ({ text: "A", offset: 1, start: 0, size: 1 }));
  gateway.on("GET /api/queue/jobs/2/output", () => ({ text: "B", offset: 1, start: 0, size: 1 }));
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
  gateway.on("GET /api/queue/jobs/1/output", () => ({ text: "A", offset: 1, start: 0, size: 1 }));
  gateway.on("GET /api/queue/jobs/6/output", (c: { query?: Record<string, unknown> }) => ({ text: said.slice(Number(c.query?.offset ?? 0)), offset: said.length, start: Number(c.query?.offset ?? 0), size: said.length }));
  const chosen = ref<QueueJob | undefined>(job());  // job 1 runs
  const { result, unmount } = await mountComposable(() => useQueueOutput(chosen));
  await tick(0);
  chosen.value = job({ id: 6, state: "done", returncode: 0 });  // the id and the state both change: two watchers fire together
  await tick(0);
  assert.equal(result.text.value, "hi\n");  // not "hi\nhi\n"
  await unmount();
});

test("a big output is read by its end and says so while its beginning is not shown, until a later read brings nothing before it", async () => {
  gateway.on("GET /api/queue/jobs/1/output", (c: { query?: Record<string, unknown> }) => (
    c.query?.offset === undefined ? { text: "tail\n", offset: 3_000_005, start: 3_000_000, size: 3_000_005 } : { text: "", offset: 3_000_005, start: 3_000_005, size: 3_000_005 }
  ));
  const chosen = ref<QueueJob | undefined>(job());
  const { result, unmount } = await mountComposable(() => useQueueOutput(chosen));
  await tick(0);
  assert.equal(result.text.value, "tail\n");
  assert.equal(result.start.value, 3_000_000);  // more than 0: the beginning is cut
  await tick(2_000);
  assert.equal(result.start.value, 3_000_000);  // the window's start does not move when the next read brings nothing
  assert.deepEqual(gateway.to("GET /api/queue/jobs/1/output").map((c) => c.query?.offset), [undefined, 3_000_005]);
  await unmount();
});

test("the window keeps the end: what is added past its bound pushes the head out on a line and says so", async () => {
  let said = "aaaa\n";
  gateway.on("GET /api/queue/jobs/1/output", (c: { query?: Record<string, unknown> }) => ({ text: said.slice(Number(c.query?.offset ?? 0)), offset: said.length, start: Number(c.query?.offset ?? 0), size: said.length }));
  const chosen = ref<QueueJob | undefined>(job());
  const { result, unmount } = await mountComposable(() => useQueueOutput(chosen, 12));
  await tick(0);
  assert.equal(result.truncated.value, false);
  said = "aaaa\nbbbb\ncccc\n";
  await tick(2_000);
  assert.equal(result.text.value, "bbbb\ncccc\n");
  assert.equal(result.truncated.value, true);
  said += "d\n";
  await tick(2_000);
  assert.equal(result.truncated.value, true);  // once cut, cut
  await unmount();
});

test("a read that shows the reader far behind reads the end again rather than catching up chunk by chunk", async () => {
  let calls = 0;
  gateway.on("GET /api/queue/jobs/1/output", (c: { query?: Record<string, unknown> }) => {
    calls += 1;
    if (calls === 1) return { text: "one\n", offset: 4, start: 0, size: 4 };
    if (c.query?.offset !== undefined) return { text: "chunk\n", offset: 10, start: 4, size: 5_000_000 };  // 5 MB were written: more than a window behind
    return { text: "the end\n", offset: 5_000_000, start: 4_999_992, size: 5_000_000 };
  });
  const chosen = ref<QueueJob | undefined>(job());
  const { result, unmount } = await mountComposable(() => useQueueOutput(chosen));
  await tick(0);
  await tick(2_000);
  assert.equal(result.text.value, "the end\n");  // the chunk was dropped for the end
  assert.equal(result.start.value, 4_999_992);
  assert.equal(result.truncated.value, true);
  assert.deepEqual(gateway.to("GET /api/queue/jobs/1/output").map((c) => c.query?.offset), [undefined, 4, undefined]);
  await unmount();
});

test("with no job chosen, nothing is read on a tick", async () => {
  const chosen = ref<QueueJob | undefined>(undefined);
  const { unmount } = await mountComposable(() => useQueueOutput(chosen));
  await tick(10_000);
  assert.equal(gateway.to("GET /api/queue/jobs/1/output").length, 0);
  await unmount();
});
