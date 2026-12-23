import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, tick, startEach } from "../../../../test/composable.ts";
import { useSessionRunning } from "./useSessionRunning.ts";

startEach(import.meta.url);

const listing = (running: number) => ({ capacity: { running, cap: 4, waiting: 0, paused: false } });

test("no runs going, and the first read not done, are no badge: only a run going is one", async () => {
  let running = 0;
  gateway.on("GET /api/sessions", () => listing(running));
  const { result, unmount } = await mountComposable(() => useSessionRunning());
  await tick(0);
  assert.equal(result.value, undefined, "0 runs: no badge");
  assert.deepEqual(gateway.to("GET /api/sessions")[0]!.query, { limit: 1 });
  running = 2;
  await tick(10_000);
  assert.deepEqual(result.value, { count: 2, title: "2 sessions en cours" }, "2 runs: a badge of 2");
  running = 0;
  await tick(10_000);
  assert.equal(result.value, undefined, "back to 0: the badge goes");
  await unmount();
});

test("before the gateway has answered there is no badge", async () => {
  gateway.on("GET /api/sessions", () => new Promise(() => {}));
  const { result, unmount } = await mountComposable(() => useSessionRunning());
  assert.equal(result.value, undefined);
  await unmount();
});

test("it reads again at each poll, and an unchanged answer leaves the count as it is", async () => {
  gateway.on("GET /api/sessions", () => listing(1));
  const { result, unmount } = await mountComposable(() => useSessionRunning());
  await tick(0);
  assert.deepEqual(result.value, { count: 1, title: "1 session en cours" });
  await tick(10_000);
  assert.deepEqual(result.value, { count: 1, title: "1 session en cours" });
  assert.equal(gateway.to("GET /api/sessions").length, 2);
  await unmount();
});
