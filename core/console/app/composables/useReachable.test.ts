import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, nuxt, settle, startEach, tick } from "../../test/composable.ts";
import { useGateway } from "./useGateway.ts";
import { usePolling } from "./usePolling.ts";
import { useReachable } from "./useReachable.ts";
import { LEDGER } from "../utils/polling.ts";

startEach(import.meta.url);

const LATEST = "GET /_nuxt/builds/latest.json";
const HEALTH = "GET /api/health";

async function page() {
  const ticks = { n: 0 };
  const host = await mountComposable(() => {
    usePolling(async () => { ticks.n += 1; }, { ms: 2000 });
    return { reach: useReachable(), read: useGateway() };
  });
  return { ...host, ticks, down: async () => { gateway.on("GET /api/boards", () => { throw gateway.failure(503, "bad gateway"); }); for (let i = 0; i < 2; i++) await host.result.read("/api/boards").catch(() => {}); } };
}

test("two reads that fail make the page down and hold the polling; a 404 and a 500 do not", async () => {
  gateway.on("GET /api/x", () => { throw gateway.failure(404, "nope"); });
  gateway.on("GET /api/y", () => { throw gateway.failure(500, "boom"); });
  gateway.on(HEALTH, () => { throw gateway.failure(503, "down"); });
  const p = await page();
  for (const path of ["/api/x", "/api/y", "/api/x", "/api/y"]) await p.result.read(path).catch(() => {});
  assert.equal(p.result.reach.state.value, "up");
  await p.down();
  assert.equal(p.result.reach.state.value, "down");
  const before = p.ticks.n;
  await tick(4000);
  assert.equal(p.ticks.n, before, "the usual reads keep quiet");
  await p.unmount();
});

test("a network error counts as a failed read", async () => {
  gateway.on("GET /api/boards", () => { throw new Error("Failed to fetch"); });
  gateway.on(HEALTH, () => { throw gateway.failure(503, "down"); });
  const p = await page();
  for (let i = 0; i < 2; i++) await p.result.read("/api/boards").catch(() => {});
  assert.equal(p.result.reach.state.value, "down");
  await p.unmount();
});

test("it probes /api/health every 1.5 s, directly; the server answers with the same build: the data is read again and the polling resumes", async () => {
  let up = false;
  gateway.on(HEALTH, () => { if (!up) throw gateway.failure(503, "down"); return { ok: true }; });
  gateway.on(LATEST, { id: "build-1" });
  const p = await page();
  await p.down();
  await tick(1500);
  await tick(1500);
  assert.equal(gateway.to(HEALTH).length, 2);
  assert.equal(p.result.reach.state.value, "down");
  up = true;
  await tick(1500);
  assert.equal(gateway.to(LATEST).length, 1);
  assert.equal(nuxt.reloads, 0);
  assert.equal(nuxt.refreshed.length, 1, "the drafts stay: the data is read again, not the page");
  assert.equal(p.result.reach.state.value, "up");
  const before = p.ticks.n;
  await tick(2000);
  assert.ok(p.ticks.n > before, "the polling is back");
  await p.unmount();
});

test("the ledger moved while the page was down: what is polled is read as soon as the polling resumes, not 30 s later", async () => {
  let up = false;
  gateway.on(HEALTH, () => { if (!up) throw gateway.failure(503, "down"); return { ok: true }; });
  const p = await page();
  LEDGER.said("before:1");
  await tick(2000);
  await p.down();
  LEDGER.lost();
  LEDGER.said("after:1");   // the stream is back before the curtain lifts
  await tick(4000);
  const before = p.ticks.n;
  up = true;
  await tick(1500);
  assert.equal(p.result.reach.state.value, "up");
  await tick(2000);
  assert.equal(p.ticks.n, before + 1);
  LEDGER.lost();
  await p.unmount();
});

test("the server answers with another build: the page reloads, behind the curtain", async () => {
  gateway.on(HEALTH, { ok: true });
  gateway.on(LATEST, { id: "build-2" });
  const p = await page();
  await p.down();
  await tick(1500);
  assert.equal(nuxt.reloads, 1);
  assert.equal(nuxt.refreshed.length, 0);
  assert.equal(p.result.reach.state.value, "down");
  await p.unmount();
});

test("a build that cannot be read is no reason to reload: the data is read again", async () => {
  gateway.on(HEALTH, { ok: true });
  const p = await page();
  await p.down();
  await tick(1500);
  assert.equal(nuxt.reloads, 0);
  assert.equal(nuxt.refreshed.length, 1);
  await p.unmount();
});

test("3 minutes without an answer: failed, and the probe stops; retry gives it another 3 minutes", async () => {
  gateway.on(HEALTH, () => { throw gateway.failure(503, "down"); });
  const p = await page();
  await p.down();
  await tick(179_000);
  assert.equal(p.result.reach.state.value, "down");
  await tick(2000);
  assert.equal(p.result.reach.state.value, "failed");
  const probes = gateway.to(HEALTH).length;
  await tick(10_000);
  assert.equal(gateway.to(HEALTH).length, probes, "no more probes");
  p.result.reach.retry();
  await settle();
  await tick(1500);
  assert.equal(p.result.reach.state.value, "down");
  assert.ok(gateway.to(HEALTH).length > probes);
  await tick(170_000);
  assert.equal(p.result.reach.state.value, "down");
  await p.unmount();
});

test("a server back after the page failed brings it back on retry", async () => {
  let up = false;
  gateway.on(HEALTH, () => { if (!up) throw gateway.failure(503, "down"); return { ok: true }; });
  const p = await page();
  await p.down();
  await tick(181_000);
  assert.equal(p.result.reach.state.value, "failed");
  up = true;
  p.result.reach.retry();
  await settle();
  await tick(1500);
  assert.equal(p.result.reach.state.value, "up");
  await p.unmount();
});

test("leaving the page lets go of the polling and of the probe", async () => {
  gateway.on(HEALTH, () => { throw gateway.failure(503, "down"); });
  const p = await page();
  await p.down();
  const ticks = p.ticks;
  await p.unmount();
  const probes = gateway.to(HEALTH).length;
  await tick(10_000);
  assert.equal(gateway.to(HEALTH).length, probes);
  const q = await mountComposable(() => { usePolling(async () => { ticks.n += 1; }, { ms: 2000 }); });
  const n = ticks.n;
  await tick(2000);
  assert.ok(ticks.n > n, "polling is not held by a page that left");
  await q.unmount();
});
