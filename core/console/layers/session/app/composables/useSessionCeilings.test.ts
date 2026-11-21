import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, tick, startEach } from "../../../../test/composable.ts";
import { useSessionCeilings } from "./useSessionCeilings.ts";

startEach(import.meta.url);

const ceilings = (cap: number, cap_source = "ledger") => ({ cap, cap_source, cap_min: 1, cap_max: 99, budget_usd: null, period: "day", spent: 0, budget_min: 0.01 });
const open = () => mountComposable(() => useSessionCeilings());

test("the ceilings are read, polled every 30 s, and a poll that answers the same leaves them as they are", async () => {
  gateway.on("GET /api/sessions/ceilings", ceilings(4, "default"));
  const { result, unmount } = await open();
  const first = result.ceilings.value;
  assert.equal(first?.cap, 4);
  await tick(29_000);
  assert.equal(gateway.to("GET /api/sessions/ceilings").length, 1, "settings: not read again every 2 s");
  await tick(1000);
  assert.equal(gateway.to("GET /api/sessions/ceilings").length, 2, "it is polled");
  assert.equal(result.ceilings.value, first, "same answer, same object: nothing drawn again");
  await unmount();
});

test("a cap set is sent, kept as the gateway answers, and the capacity read again", async () => {
  gateway.on("GET /api/sessions/ceilings", ceilings(4, "default"));
  gateway.on("GET /api/sessions", { capacity: { running: 0, cap: 4, waiting: 0, paused: false } });
  gateway.on("PUT /api/sessions/ceilings", ceilings(1));
  const { result, unmount } = await open();
  const before = gateway.to("GET /api/sessions").length;
  assert.equal(await result.set(1), true);
  assert.deepEqual(gateway.to("PUT /api/sessions/ceilings").at(-1)?.body, { cap: 1 });
  assert.equal(result.ceilings.value?.cap, 1);
  assert.equal(result.ceilings.value?.cap_source, "ledger");
  assert.ok(gateway.to("GET /api/sessions").length > before, "the badge's capacity is read again");
  await unmount();
});

test("handing the cap back to the environment sends reset_cap", async () => {
  gateway.on("GET /api/sessions/ceilings", ceilings(1));
  gateway.on("PUT /api/sessions/ceilings", ceilings(6, "env"));
  const { result, unmount } = await open();
  assert.equal(await result.reset(), true);
  assert.deepEqual(gateway.to("PUT /api/sessions/ceilings").at(-1)?.body, { reset_cap: true });
  assert.equal(result.ceilings.value?.cap_source, "env");
  await unmount();
});

test("a refusal keeps the gateway's French message, and the cap as it was", async () => {
  gateway.on("GET /api/sessions/ceilings", ceilings(4, "default"));
  gateway.on("PUT /api/sessions/ceilings", () => { throw gateway.failure(409, "seul le Directeur règle les plafonds"); });
  const { result, unmount } = await open();
  assert.equal(await result.set(2), false);
  assert.match(result.failure.value, /seul le Directeur règle les plafonds/);
  assert.equal(result.ceilings.value?.cap, 4);
  await unmount();
});

test("a budget set is sent with its period, kept as the gateway answers, and the capacity read again", async () => {
  gateway.on("GET /api/sessions/ceilings", ceilings(4, "default"));
  gateway.on("GET /api/sessions", { capacity: { running: 0, cap: 4, waiting: 0, paused: false } });
  gateway.on("PUT /api/sessions/ceilings", { ...ceilings(4, "default"), budget_usd: 12.5, period: "week" });
  const { result, unmount } = await open();
  const before = gateway.to("GET /api/sessions").length;
  assert.equal(await result.setBudget(12.5, "week"), true);
  assert.deepEqual(gateway.to("PUT /api/sessions/ceilings").at(-1)?.body, { budget_usd: 12.5, period: "week" });
  assert.equal(result.ceilings.value?.budget_usd, 12.5);
  assert.ok(gateway.to("GET /api/sessions").length > before, "the badge's capacity is read again");
  await unmount();
});

test("lifting the budget sends no_budget", async () => {
  gateway.on("GET /api/sessions/ceilings", { ...ceilings(4, "default"), budget_usd: 5 });
  gateway.on("PUT /api/sessions/ceilings", ceilings(4, "default"));
  const { result, unmount } = await open();
  assert.equal(await result.clearBudget(), true);
  assert.deepEqual(gateway.to("PUT /api/sessions/ceilings").at(-1)?.body, { no_budget: true });
  assert.equal(result.ceilings.value?.budget_usd, null);
  await unmount();
});

test("a budget refused keeps the gateway's French message, and the budget as it was", async () => {
  gateway.on("GET /api/sessions/ceilings", { ...ceilings(4, "default"), budget_usd: 5 });
  gateway.on("PUT /api/sessions/ceilings", () => { throw gateway.failure(422, "le budget est d'au moins 0,01 $"); });
  const { result, unmount } = await open();
  assert.equal(await result.setBudget(0, "day"), false);
  assert.match(result.failure.value, /au moins 0,01/);
  assert.equal(result.ceilings.value?.budget_usd, 5);
  await unmount();
});
