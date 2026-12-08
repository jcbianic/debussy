// The whole text of a step, read on demand and once (341, T3): its state per step (`n:i`), 150 ms before « slow », a Hub that does not answer, a stream that is gone.
import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, settle, startEach, tick } from "../../../../test/composable.ts";
import { useSessionVerbatim, type StepRead } from "./useSessionVerbatim.ts";

startEach(import.meta.url);

const ROUTE = "GET /api/sessions/s1/verbatim";
const answer = (read = true, say = "tout") => ({ session: "s1", runs: [{ n: 1, id: "r1", read, told: [], steps: read ? [{ i: 1, say, tool: null }] : [], result: "" }] });
const open = (sig = (n: number, i: number) => `${n}:${i}`) => mountComposable(() => useSessionVerbatim(() => "s1", sig));
const held = () => { let release!: () => void; const gate = new Promise<void>((r) => { release = r; }); return { gate, release }; };

test("a step is read once, at the asking, and its whole text is kept under n:i", async () => {
  gateway.on(ROUTE, answer());
  const { result: v, unmount } = await open();
  assert.equal(gateway.to(ROUTE).length, 0);
  v.read(1, 1);
  v.read(1, 1);
  await settle();
  assert.equal(gateway.to(ROUTE).length, 1);
  assert.deepEqual(gateway.to(ROUTE)[0]!.query, { run: 1, step: 1 });
  assert.equal(v.reads["1:1"]?.state, "whole");
  assert.equal(v.reads["1:1"]?.step?.say, "tout");
  await unmount();
});

test("« slow » comes only after 150 ms of waiting; a quick answer never shows it", async () => {
  const { gate, release } = held();
  gateway.on(ROUTE, async () => { await gate; return answer(); });
  const { result: v, unmount } = await open();
  v.read(1, 1);
  await tick(149);
  assert.equal(v.reads["1:1"]?.state, "reading");
  await tick(1);
  assert.equal(v.reads["1:1"]?.state, "slow");
  release();
  await settle();
  assert.equal(v.reads["1:1"]?.state, "whole");
  await unmount();
});

test("a Hub that fails says « down », and retry reads again", async () => {
  gateway.on(ROUTE, () => { throw gateway.failure(503, "hub muet"); });
  const { result: v, unmount } = await open();
  v.read(1, 1);
  await settle();
  assert.equal(v.reads["1:1"]?.state, "down");
  gateway.on(ROUTE, answer());
  v.retry(1, 1);
  await settle();
  assert.equal(v.reads["1:1"]?.state, "whole");
  assert.equal(gateway.to(ROUTE).length, 2);
  await unmount();
});

test("a stream that is not there (read=false, or a 404) says « gone »", async () => {
  gateway.on(ROUTE, answer(false));
  const { result: v, unmount } = await open();
  v.read(1, 1);
  await settle();
  assert.equal(v.reads["1:1"]?.state, "gone");
  gateway.on(ROUTE, () => { throw gateway.failure(404, "inconnu"); });
  v.read(1, 2);
  await settle();
  assert.equal(v.reads["1:2"]?.state, "gone");
  await unmount();
});

test("a step whose size changed in the light view is read again", async () => {
  gateway.on(ROUTE, answer());
  let size = 10;
  const { result: v, unmount } = await open((n, i) => `${n}:${i}:${size}`);
  v.read(1, 1);
  await settle();
  size = 20;
  v.read(1, 1);
  await settle();
  assert.equal(gateway.to(ROUTE).length, 2);
  v.read(1, 1);
  await settle();
  assert.equal(gateway.to(ROUTE).length, 2);
  await unmount();
});

test("341:B1 what was read of one session is not given for another: a new session forgets every step", async () => {
  gateway.on(ROUTE, answer());
  gateway.on("GET /api/sessions/s2/verbatim", answer(true, "autre"));
  const { ref } = await import("vue");
  const key = ref("s1");
  const { result: v, unmount } = await mountComposable(() => useSessionVerbatim(() => key.value));
  v.read(1, 1);
  await settle();
  assert.equal(v.reads["1:1"]?.step?.say, "tout");
  key.value = "s2";
  await settle();
  assert.equal(v.reads["1:1"], undefined);
  v.read(1, 1);
  await settle();
  assert.equal((v.reads as Record<string, StepRead>)["1:1"]?.step?.say, "autre");
  await unmount();
});
