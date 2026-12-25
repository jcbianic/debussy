import { test } from "node:test";
import assert from "node:assert/strict";
import { ref, watch } from "vue";
import { gateway, mountComposable, start, stop, tick, startEach } from "../../test/composable.ts";
import { usePolledRead } from "./usePolledRead.ts";
import { pausePolling, usePolling } from "./usePolling.ts";
import { LEDGER } from "../utils/polling.ts";

startEach(import.meta.url);

test("it reads at once, then again every period", async () => {
  gateway.on("GET /api/a", { n: 1 });
  const { result, unmount } = await mountComposable(() => usePolledRead("a", () => $fetch<{ n: number }>("/api/a"), { ms: 1000 }));
  assert.deepEqual(result.data.value, { n: 1 });
  gateway.on("GET /api/a", { n: 2 });
  await tick(1000);
  assert.deepEqual(result.data.value, { n: 2 });
  assert.equal(gateway.to("GET /api/a").length, 2);
  await unmount();
  await tick(5000);
  assert.equal(gateway.to("GET /api/a").length, 2, "nothing is read once unmounted");
});

test("two readers of one key share one timer", async () => {
  gateway.on("GET /api/a", { n: 1 });
  const read = () => usePolledRead("a", () => $fetch("/api/a"), { ms: 1000 });
  const first = await mountComposable(read);
  const second = await mountComposable(read);
  const before = gateway.to("GET /api/a").length;
  await tick(1000);
  assert.equal(gateway.to("GET /api/a").length - before, 1);
  await first.unmount();
  await tick(1000);
  assert.equal(gateway.to("GET /api/a").length - before, 2, "the timer stays while one reader is there");
  await second.unmount();
});

test("a key that changes moves the timer and reads the new data", async () => {
  gateway.on("GET /api/x", { id: "x" });
  gateway.on("GET /api/y", { id: "y" });
  const id = ref("x");
  const { result, unmount } = await mountComposable(() => usePolledRead(() => id.value, () => $fetch(`/api/${id.value}`), { ms: 1000 }));
  assert.deepEqual(result.data.value, { id: "x" });
  id.value = "y";
  await tick(0);
  assert.deepEqual(result.data.value, { id: "y" });
  const x = gateway.to("GET /api/x").length;
  await tick(1000);
  assert.equal(gateway.to("GET /api/x").length, x, "the old key is no longer polled");
  assert.equal(gateway.to("GET /api/y").length, 2);
  await unmount();
});

test("a read answered not found is no longer polled; a gateway down is", async () => {
  gateway.on("GET /api/a", () => { throw gateway.failure(404, "introuvable"); });
  const { result, unmount } = await mountComposable(() => usePolledRead("a", () => $fetch("/api/a"), { ms: 1000 }));
  assert.equal(gateway.to("GET /api/a").length, 1);
  await tick(3000);
  assert.equal(gateway.to("GET /api/a").length, 1);
  assert.ok(result.error.value);
  await unmount();

  gateway.calls.length = 0;
  gateway.on("GET /api/b", () => { throw gateway.failure(502, "passerelle"); });
  const down = await mountComposable(() => usePolledRead("b", () => $fetch("/api/b"), { ms: 1000 }));
  await tick(2000);
  assert.equal(gateway.to("GET /api/b").length, 3);
  await down.unmount();
});

test("`when` decides on each tick, from the data as it stands", async () => {
  gateway.on("GET /api/a", { running: false });
  const { unmount } = await mountComposable(() => usePolledRead("a", () => $fetch<{ running: boolean }>("/api/a"), { ms: 1000, when: (d) => !!d?.running }));
  await tick(3000);
  assert.equal(gateway.to("GET /api/a").length, 1, "not polled while it does not run");
  await unmount();
});

test("a reader not shown reads nothing, its first read included: `during` holds the timer only while it is true, and reads at once when it becomes true", async () => {
  gateway.on("GET /api/a", { n: 1 });
  const shown = ref(false);
  const { result, unmount } = await mountComposable(() => usePolledRead("a", () => $fetch("/api/a"), { ms: 1000, during: () => shown.value }));
  await tick(3000);
  assert.deepEqual([gateway.to("GET /api/a").length, result.data.value], [0, undefined], "the Home's reads on another page: none, on the server neither");
  shown.value = true;
  await tick(0);
  assert.deepEqual([gateway.to("GET /api/a").length, result.data.value], [1, { n: 1 }], "read at once when it becomes true");
  await tick(1000);
  assert.equal(gateway.to("GET /api/a").length, 2, "then polled");
  shown.value = false;
  await tick(0);
  await tick(3000);
  assert.equal(gateway.to("GET /api/a").length, 2, "and no longer once it is false again");
  await unmount();
});

test("a reader shown at setup reads at once; one shown later whose read failed reads its new key at once all the same", async () => {
  gateway.on("GET /api/x", () => { throw gateway.failure(500, "panne"); });
  gateway.on("GET /api/y", { id: "y" });
  const shown = ref(true);
  const id = ref("x");
  const at = await mountComposable(() => usePolledRead("at-once", () => $fetch("/api/y"), { ms: 1000, during: () => shown.value }));
  assert.equal(gateway.to("GET /api/y").length, 1, "shown at setup: read as any read");
  await at.unmount();
  shown.value = false;
  const { result, unmount } = await mountComposable(() => usePolledRead(() => id.value, () => $fetch(`/api/${id.value}`), { ms: 1000, during: () => shown.value }));
  shown.value = true;
  await tick(0);
  assert.ok(result.error.value, "read once shown, and failed: nothing held for the key");
  id.value = "y";
  await tick(0);
  assert.deepEqual([gateway.to("GET /api/y").length, result.data.value], [2, { id: "y" }], "its new key read at once, not at the timer's next tick");
  await unmount();
});

test("a reader held back by `during` does not hold back another reader of the same key", async () => {
  gateway.on("GET /api/a", { n: 1 });
  const page = await mountComposable(() => usePolledRead("a", () => $fetch("/api/a"), { ms: 1000 }));
  const shell = await mountComposable(() => usePolledRead("a", () => $fetch("/api/a"), { ms: 1000, during: () => false }));
  const before = gateway.to("GET /api/a").length;
  await tick(2000);
  assert.equal(gateway.to("GET /api/a").length - before, 2, "the page's reader keeps the key polled");
  await shell.unmount();
  await page.unmount();
});

test("while the gateway's stream is open, a read of the ledger waits for a move, or 30 s; one outside the ledger keeps its period", async () => {
  gateway.on("GET /api/a", { n: 1 });
  gateway.on("GET /api/trace", { n: 1 });
  const ledger = await mountComposable(() => usePolledRead("a", () => $fetch("/api/a"), { ms: 1000 }));
  const trace = await mountComposable(() => usePolledRead("trace", () => $fetch("/api/trace"), { ms: 1000, outside: true }));
  try {
    LEDGER.said("g:1");
    await tick(5000);
    assert.equal(gateway.to("GET /api/a").length, 2, "the stream opened: what was read before it is read once more, at the period's tick, then nothing moved: not read again");
    assert.equal(gateway.to("GET /api/trace").length, 6, "a trace is a file: nothing says it moved, it is read on its period");
    LEDGER.said("g:2");
    await tick(1000);
    assert.equal(gateway.to("GET /api/a").length, 3, "the ledger moved: read");
    await tick(30_000);
    assert.equal(gateway.to("GET /api/a").length, 4, "30 s with no move: read all the same");
    LEDGER.lost();
    await tick(1000);
    assert.equal(gateway.to("GET /api/a").length, 5, "the stream lost: every period again");
  } finally {
    LEDGER.lost();
    await ledger.unmount();
    await trace.unmount();
  }
});

test("a move said between a page's setup, which read, and its timers' start, once it is mounted, is read at the first period", async () => {
  LEDGER.said("g:1");
  gateway.on("GET /api/a", { n: 1 });
  const still = await mountComposable(() => usePolledRead("still", () => $fetch("/api/a"), { ms: 1000 }));
  await tick(2000);
  assert.equal(gateway.to("GET /api/a").length, 1, "nothing moved");
  await still.unmount();
  const moved = await mountComposable(() => { const read = usePolledRead("moved", () => $fetch("/api/a"), { ms: 1000 }); LEDGER.said("g:2"); return read; });
  await tick(2000);
  assert.equal(gateway.to("GET /api/a").length, 3, "read as it was set up, then once more");
  await moved.unmount();
});

test("a poll counts from when what the page draws was asked: one seen again is read 30 s after that, not after it arrived", async () => {
  LEDGER.said("g:1");
  let reads = 0;
  const { unmount } = await mountComposable(() => usePolling(async () => { reads += 1; }, { ms: 1000, age: () => 28_000 }));
  await tick(1000);
  assert.equal(reads, 0);
  await tick(1000);
  assert.equal(reads, 1);
  await tick(5000);
  assert.equal(reads, 1, "and from then on, from its last read");
  await unmount();
});

function hide(hidden: boolean) {
  Object.defineProperty(document, "hidden", { configurable: true, get: () => hidden });
  document.dispatchEvent(new Event("visibilitychange"));
}

test("a hidden page reads nothing; shown again, it reads at once, then every period", async (t) => {
  t.after(() => { delete (document as { hidden?: boolean }).hidden; });
  gateway.on("GET /api/a", { n: 1 });
  const { result, unmount } = await mountComposable(() => usePolledRead("a", () => $fetch<{ n: number }>("/api/a"), { ms: 1000 }));
  hide(true);
  gateway.on("GET /api/a", { n: 2 });
  await tick(5000);
  assert.equal(gateway.to("GET /api/a").length, 1, "nothing read for a tab nobody looks at");
  hide(false);
  await tick(0);
  assert.deepEqual([gateway.to("GET /api/a").length, result.data.value], [2, { n: 2 }]);
  await tick(1000);
  assert.equal(gateway.to("GET /api/a").length, 3);
  await unmount();
});

test("an answer that says the same keeps the data as it is: what draws it is not drawn again", async () => {
  gateway.on("GET /api/a", { cards: [{ id: 1 }] });
  const { result, unmount } = await mountComposable(() => usePolledRead("a", () => $fetch("/api/a"), { ms: 1000 }));
  const first = result.data.value;
  let drawn = 0;
  const stop = watch(result.data, () => { drawn++; });
  await tick(3000);
  assert.equal(gateway.to("GET /api/a").length, 4);
  assert.equal(result.data.value, first, "the same object");
  assert.equal(drawn, 0);
  gateway.on("GET /api/a", { cards: [{ id: 1 }, { id: 2 }] });
  await tick(1000);
  assert.deepEqual([result.data.value, drawn], [{ cards: [{ id: 1 }, { id: 2 }] }, 1]);
  stop();
  await unmount();
});

test("a composable left mounted fails its test and is unmounted: the timer it held is given back to whoever takes its key next", async () => {
  gateway.on("GET /api/a", { n: 1 });
  await mountComposable(() => usePolledRead("a", () => $fetch("/api/a"), { ms: 1000 }));
  assert.throws(stop, /1 composable\(s\) left mounted/);
  start();
  gateway.on("GET /api/a", { n: 1 });
  const { unmount } = await mountComposable(() => usePolledRead("a", () => $fetch("/api/a"), { ms: 1000 }));
  await tick(1000);
  assert.equal(gateway.to("GET /api/a").length, 2);
  await unmount();
});

test("polling paused reads nothing, and reads again once it is resumed", async () => {
  gateway.on("GET /api/a", { n: 1 });
  const { unmount } = await mountComposable(() => usePolledRead("a", () => $fetch("/api/a"), { ms: 1000 }));
  const resume = pausePolling();
  await tick(3000);
  assert.equal(gateway.to("GET /api/a").length, 1, "a page about to leave reads nothing: what it reads may be gone");
  resume();
  await tick(1000);
  assert.equal(gateway.to("GET /api/a").length, 2);
  await unmount();
});

test("a gateway slower than the period is not asked again while it works: its answer is drawn, then it rests", async () => {
  gateway.on("GET /api/a", { n: 1 });
  const { result, unmount } = await mountComposable(() => usePolledRead("a", () => $fetch<{ n: number }>("/api/a"), { ms: 1000 }));
  let answer!: (v: unknown) => void;
  gateway.on("GET /api/a", () => new Promise((done) => { answer = done; }));
  await tick(4000);
  assert.equal(gateway.to("GET /api/a").length, 2, "asked once, whatever the periods gone by");
  answer({ n: 2 });
  await tick(1000);
  assert.deepEqual(result.data.value, { n: 2 });
  await tick(10_000);
  assert.equal(gateway.to("GET /api/a").length, 2, "it took 4 s: a loaded machine is left to rest");
  await tick(8000);
  assert.equal(gateway.to("GET /api/a").length, 3);
  answer({ n: 3 });
  await unmount();
});
