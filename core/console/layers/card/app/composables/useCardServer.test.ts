import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, settle, startEach, tick } from "../../../../test/composable.ts";
import { useCardServer } from "./useCardServer.ts";

startEach(import.meta.url);

const server = (state: string, more: Record<string, unknown> = {}) => ({ name: "app", state, port: 5173, started_at: "", up_at: "", until: "", why: "", code: null, tail: [], commit: "abc1234", path: "", run: ["pnpm", "dev"], cwd: "", within: 60, ...more });
const reads = () => gateway.to("GET /api/cards/1/servers/app").length;

test("while it starts the read repeats every 2 s, and when it is off nothing is read again", async () => {
  let state = "starting";
  gateway.on("GET /api/cards/1/servers/app", () => server(state));
  const { result, unmount } = await mountComposable(() => useCardServer(() => "1", () => "app", () => true));
  await settle();
  assert.equal(result.server.value?.state, "starting");
  const first = reads();
  await tick(2000);
  assert.equal(reads(), first + 1);
  await tick(2000);
  assert.equal(reads(), first + 2);
  state = "off";
  await tick(2000);
  const atRest = reads();
  await tick(60_000);
  assert.equal(reads(), atRest, "off: the console rests");
  await unmount();
});

test("while it runs the read is every 15 s", async () => {
  gateway.on("GET /api/cards/1/servers/app", () => server("up"));
  const { unmount } = await mountComposable(() => useCardServer(() => "1", () => "app", () => true));
  await settle();
  const first = reads();
  await tick(14_000);
  assert.equal(reads(), first);
  await tick(1000);
  assert.equal(reads(), first + 1);
  await unmount();
});

test("a page that is no server's reads nothing", async () => {
  gateway.on("GET /api/cards/1/servers/app", () => server("off"));
  const { result, unmount } = await mountComposable(() => useCardServer(() => "1", () => "app", () => false));
  await settle();
  assert.equal(reads(), 0);
  assert.equal(result.server.value, null);
  await unmount();
});

test("start and stop send the Director's act, show the answer at once, and a refusal is its why", async () => {
  gateway.on("GET /api/cards/1/servers/app", () => server("off"));
  gateway.on("POST /api/cards/1/servers/app", () => server("starting"));
  gateway.on("DELETE /api/cards/1/servers/app", () => server("off", { why: "manual" }));
  const { result, unmount } = await mountComposable(() => useCardServer(() => "1", () => "app", () => true));
  await settle();
  assert.equal(await result.start(), true);
  assert.equal(result.server.value?.state, "starting");
  assert.equal(await result.stop(), true);
  assert.deepEqual([result.server.value?.state, result.server.value?.why], ["off", "manual"]);
  gateway.on("POST /api/cards/1/servers/app", () => { throw gateway.failure(409, "« L'application » n'est pas déposé"); });
  assert.equal(await result.start(), false);
  assert.match(result.failure.value, /pas déposé/);
  await unmount();
});
