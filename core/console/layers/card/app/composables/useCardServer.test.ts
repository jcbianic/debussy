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
  const { result, unmount } = await mountComposable(() => useCardServer(() => "1", () => "app"));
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
  const { unmount } = await mountComposable(() => useCardServer(() => "1", () => "app"));
  await settle();
  const first = reads();
  await tick(14_000);
  assert.equal(reads(), first);
  await tick(1000);
  assert.equal(reads(), first + 1);
  await unmount();
});

test("the address is the other host's, empty without a port", async () => {
  gateway.on("GET /api/cards/1/servers/app", () => server("off", { port: 0, path: "/panier" }));
  const { result, unmount } = await mountComposable(() => useCardServer(() => "1", () => "app"));
  await settle();
  assert.equal(result.url.value, "");
  gateway.on("POST /api/cards/1/servers/app", () => server("up", { port: 5173, path: "/panier" }));
  await result.start();
  assert.equal(result.url.value, "http://localhost:5173/panier");
  await unmount();
});

test("start and stop send the Director's act, show the answer at once, and a refusal is its why", async () => {
  gateway.on("GET /api/cards/1/servers/app", () => server("off"));
  gateway.on("POST /api/cards/1/servers/app", () => server("starting"));
  gateway.on("DELETE /api/cards/1/servers/app", () => server("off", { why: "manual" }));
  const { result, unmount } = await mountComposable(() => useCardServer(() => "1", () => "app"));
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

const refusedFull = () => Object.assign(gateway.failure(409, "2/2 serveurs en cours : 171/app (34 min), 176/docs (12 min)"), { data: { detail: "2/2 serveurs en cours", code: "SERVERS" } });
const live = (card: number, type: string) => ({ card, title: `Carte ${card}`, type, label: type, state: "up", port: 5000, started_at: "", until: "", why: "" });

test("a launch refused at the ceiling reads the servers that live, and ■ stops another card's and reads them again; nothing starts by itself (T3)", async () => {
  let lives = [live(171, "app"), live(176, "docs")];
  gateway.on("GET /api/cards/1/servers/app", () => server("off"));
  gateway.on("POST /api/cards/1/servers/app", () => { throw refusedFull(); });
  gateway.on("GET /api/cards/servers", () => ({ servers: lives }));
  gateway.on("DELETE /api/cards/171/servers/app", () => { lives = lives.filter((s) => s.card !== 171); return server("off", { why: "manual" }); });
  const { result, unmount } = await mountComposable(() => useCardServer(() => "1", () => "app"));
  await settle();
  assert.equal(result.full.value.length, 0);
  assert.equal(await result.start(), false);
  assert.equal(result.failure.value, "", "the ceiling is said by the list of servers alone, never by a raw error above it");
  assert.deepEqual(result.full.value.map((s) => s.card), [171, 176]);
  assert.equal(await result.stopOther(171, "app"), true);
  assert.deepEqual(result.full.value.map((s) => s.card), [176]);
  assert.equal(gateway.to("POST /api/cards/1/servers/app").length, 1, "no relaunch by itself");
  await unmount();
});

test("another refusal does not read the servers, and a launch that goes through clears the list", async () => {
  gateway.on("GET /api/cards/1/servers/app", () => server("off"));
  gateway.on("GET /api/cards/servers", () => ({ servers: [live(171, "app")] }));
  gateway.on("POST /api/cards/1/servers/app", () => { throw gateway.failure(409, "pas déposé"); });
  const { result, unmount } = await mountComposable(() => useCardServer(() => "1", () => "app"));
  await settle();
  await result.start();
  assert.equal(gateway.to("GET /api/cards/servers").length, 0);
  gateway.on("POST /api/cards/1/servers/app", () => { throw refusedFull(); });
  await result.start();
  assert.equal(result.full.value.length, 1);
  gateway.on("POST /api/cards/1/servers/app", () => server("starting"));
  await result.start();
  assert.equal(result.full.value.length, 0);
  await unmount();
});
