import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, settle, startEach } from "../../../../test/composable.ts";
import { detail } from "../../test/fixtures.ts";
import { useCardRelief } from "./useCardRelief.ts";

startEach(import.meta.url);

const reads = () => gateway.to("GET /api/cards/1").length;
const start = async () => {
  gateway.on("GET /api/cards/1", detail());
  const mounted = await mountComposable(() => useCardRelief(() => "1"));
  await settle();
  return { ...mounted, before: reads() };
};

test("the handler is relieved with its reason, and the card is read again", async () => {
  gateway.on("POST /api/cards/1/relieve", { outcome: "started", session: "s2", name: "card-1" });
  const { result, unmount, before } = await start();
  assert.equal(await result.relieve("  une version plus claire "), true);
  assert.deepEqual(gateway.to("POST /api/cards/1/relieve").at(-1)!.body, { reason: "une version plus claire" });
  assert.equal(reads(), before + 1);
  await unmount();
});

test("a refusal is its why, and reads nothing again", async () => {
  gateway.on("POST /api/cards/1/relieve", () => { throw gateway.failure(409, "carte 1 : son handler ou une de ses délégations travaille, arrête d'abord le run"); });
  const { result, unmount, before } = await start();
  assert.equal(await result.relieve("x"), false);
  assert.match(result.relieving.failure.value, /travaille/);
  assert.equal(reads(), before);
  await unmount();
});

test("the handler is asked to go on by the board's own route; held back, it says why (UX 57)", async () => {
  gateway.on("POST /api/cards/1/relaunch", { outcome: "resumed", why: "", session: "s1", name: "card-1" });
  const { result, unmount, before } = await start();
  assert.equal(await result.relaunch(), true);
  assert.deepEqual([gateway.to("POST /api/cards/1/relaunch").length, reads(), result.held.value], [1, before + 1, ""]);
  gateway.on("POST /api/cards/1/relaunch", { outcome: "held", why: "la file est en pause", session: "s1", name: "card-1" });
  await result.relaunch();
  assert.equal(result.held.value, "la file est en pause");
  await unmount();
});
