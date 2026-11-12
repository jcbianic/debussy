import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, tick, startEach } from "../../../../test/composable.ts";
import { useSessionRunning } from "./useSessionRunning.ts";

startEach(import.meta.url);

const listing = (running: number) => ({ capacity: { running, cap: 4, waiting: 0, paused: false } });

test("the runs going are null until read, then the capacity's, whatever page is shown", async () => {
  gateway.on("GET /api/sessions", () => listing(0));
  const { result, unmount } = await mountComposable(() => useSessionRunning());
  await tick(0);
  assert.equal(result.value, 0);
  assert.deepEqual(gateway.to("GET /api/sessions")[0]!.query, { limit: 1 });
  await unmount();
});

test("it reads again at each poll: a run that starts changes the count, and an unchanged answer leaves it as it is", async () => {
  let answer = 1;
  gateway.on("GET /api/sessions", () => listing(answer));
  const { result, unmount } = await mountComposable(() => useSessionRunning());
  await tick(0);
  assert.equal(result.value, 1);
  await tick(2000);
  assert.equal(result.value, 1);
  assert.equal(gateway.to("GET /api/sessions").length, 2);
  answer = 3;
  await tick(2000);
  assert.equal(result.value, 3);
  await unmount();
});
