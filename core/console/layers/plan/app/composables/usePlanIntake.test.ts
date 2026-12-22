import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, nuxt, startEach } from "../../../../test/composable.ts";
import { usePlanIntake } from "./usePlanIntake.ts";

startEach(import.meta.url);

const LOAD = { key: "intake:3", board: "p", board_name: "Produit", capacity: 4, running: 4, queued: 1, full: true, paused: false, addressee: "", addressee_name: "", runner_name: "", absent: "", received: [] };
const CARD = { id: 12, title: "Un tri", board: "p" };

function serve() {
  gateway.on("GET /api/plan", { cut: { columns: "horizon", rows: "none", scope: "all" }, columns: [], triage: [] });
  gateway.on("GET /api/plan/intakes/3/arming", LOAD);
  gateway.on("POST /api/plan/intakes/3/arm", CARD);
}

test("the load of the board is read once, when the arming opens, and not before", async () => {
  serve();
  const { result, unmount } = await mountComposable(() => usePlanIntake());
  assert.equal(gateway.to("GET /api/plan/intakes/3/arming").length, 0);
  await result.open("intake:3");
  assert.equal(gateway.to("GET /api/plan/intakes/3/arming").length, 1);
  assert.deepEqual({ ...result.load.value }, LOAD);
  assert.equal(result.arming.value, "intake:3");
  await unmount();
});

test("confirming arms the intake, tells the card in a toast, reads the plan again and closes", async () => {
  serve();
  const { result, unmount } = await mountComposable(() => usePlanIntake());
  await result.open("intake:3");
  const reads = gateway.to("GET /api/plan").length;
  assert.equal(await result.confirm(), true);
  assert.equal(gateway.to("POST /api/plan/intakes/3/arm").length, 1);
  assert.ok(gateway.to("GET /api/plan").length > reads);
  assert.match(nuxt.toasts.at(-1)!.title, /12/);
  assert.equal(result.arming.value, "");
  assert.equal(result.load.value, null);
  await unmount();
});

test("cancelling closes the arming and arms nothing", async () => {
  serve();
  const { result, unmount } = await mountComposable(() => usePlanIntake());
  await result.open("intake:3");
  result.cancel();
  assert.equal(result.arming.value, "");
  assert.equal(gateway.to("POST /api/plan/intakes/3/arm").length, 0);
  await unmount();
});

test("a refusal is told in the panel, which stays open, and no card is claimed", async () => {
  serve();
  gateway.on("POST /api/plan/intakes/3/arm", () => { throw gateway.failure(409, "intake:3 a déjà sa carte : #7", "ARMED"); });
  const { result, unmount } = await mountComposable(() => usePlanIntake());
  await result.open("intake:3");
  assert.equal(await result.confirm(), false);
  assert.match(result.failure.value, /déjà sa carte/);
  assert.equal(result.arming.value, "intake:3");
  await unmount();
});

test("two clicks on confirm send one arming", async () => {
  serve();
  const { result, unmount } = await mountComposable(() => usePlanIntake());
  await result.open("intake:3");
  await Promise.all([result.confirm(), result.confirm()]);
  assert.equal(gateway.to("POST /api/plan/intakes/3/arm").length, 1);
  await unmount();
});

test("633:C5 an arming refused when it opens is told in a toast, the why under it, and does not open", async () => {
  serve();
  gateway.on("GET /api/plan/intakes/3/arming", () => { throw gateway.failure(409, "seule une entrée prête s'arme", "NOT_READY"); });
  const { result, unmount } = await mountComposable(() => usePlanIntake());
  assert.equal(await result.open("intake:3"), false);
  assert.equal(result.arming.value, "");
  assert.equal(nuxt.toasts.at(-1)!.title, "Armement refusé");
  assert.match(nuxt.toasts.at(-1)!.description!, /prête/);
  await unmount();
});
