import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, tick, startEach } from "../../test/composable.ts";
import { useReword } from "./useReword.ts";

startEach(import.meta.url);

const ask = { draft: "bonjour", surface: "card-brief", about: "board:abc123" } as const;
const told = { outcome: "started", session: "s1", name: "reword-1", run: "r1", n: 1, why: "" };

test("it posts the draft, then reads the proposal again while it works, and stops once it is done", async () => {
  gateway.on("POST /api/agents/rewordings", told);
  gateway.on("GET /api/agents/rewordings/s1", { state: "working", text: "", why: "" });
  const { result, unmount } = await mountComposable(() => useReword());
  assert.equal(await result.ask(ask), "s1");
  assert.deepEqual(gateway.to("POST /api/agents/rewordings")[0]?.body, ask);
  assert.equal(result.seen.s1?.state, "working");
  await tick(2000);
  assert.equal(gateway.to("GET /api/agents/rewordings/s1").length >= 1, true);
  gateway.on("GET /api/agents/rewordings/s1", { state: "done", text: "Bonjour.", why: "" });
  await tick(2000);
  assert.deepEqual(result.seen.s1, { state: "done", text: "Bonjour.", why: "" });
  const reads = gateway.to("GET /api/agents/rewordings/s1").length;
  await tick(10000);
  assert.equal(gateway.to("GET /api/agents/rewordings/s1").length, reads, "a finished proposal is not read again");
  await unmount();
});

test("a request held by a barrier starts as held, with its reason", async () => {
  gateway.on("POST /api/agents/rewordings", { ...told, outcome: "held", why: "le budget est atteint" });
  const { result, unmount } = await mountComposable(() => useReword());
  await result.ask(ask);
  assert.deepEqual(result.seen.s1, { state: "held", text: "", why: "le budget est atteint" });
  await unmount();
});

test("cancelling stops the session and forgets the proposal", async () => {
  gateway.on("POST /api/agents/rewordings", told);
  gateway.on("POST /api/sessions/s1/stop", { ok: true });
  const { result, unmount } = await mountComposable(() => useReword());
  await result.ask(ask);
  await result.cancel("s1");
  assert.equal(gateway.to("POST /api/sessions/s1/stop").length, 1);
  assert.equal(result.seen.s1, undefined);
  await unmount();
});

test("a refused request throws and keeps nothing", async () => {
  gateway.on("POST /api/agents/rewordings", () => { throw gateway.failure(409, "Debussy est en pause"); });
  const { result, unmount } = await mountComposable(() => useReword());
  await assert.rejects(result.ask(ask));
  assert.deepEqual(Object.keys(result.seen), []);
  await unmount();
});
