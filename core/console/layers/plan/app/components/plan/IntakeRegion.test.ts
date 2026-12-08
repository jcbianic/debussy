// The arming's region on the fake gateway: opened on an intake, it reads the load of its board once, shows it in the confirmation, arms on
// confirm and says it is done; a refusal stays in the dialog.
import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { gateway, settle, startEach } from "../../../../../test/composable.ts";
import IntakeRegion from "./IntakeRegion.vue";

startEach(import.meta.url);

const LOAD = { key: "intake:3", board: "p", board_name: "Produit", capacity: 4, running: 4, queued: 1, full: true, paused: false, addressee: "", addressee_name: "", runner_name: "", absent: "", received: [] };
const intake = { key: "intake:3", source: "idea", title: "Un tri", brief: "", board: "p", group: "", type: "idea", triage: "ready", reason: "", done_by: null, merged_into: "", card: null, horizon: "", created_at: "2026-12-01T10:00:00Z", created_by: "director", created_by_name: "director" };

function serve() {
  gateway.on("GET /api/plan", { cut: { columns: "horizon", rows: "none", scope: "all" }, columns: [{ key: "", live: false, tiles: [{ kind: "intake", intake }] }], triage: [] });
  gateway.on("GET /api/plan/intakes/3/arming", LOAD);
  gateway.on("POST /api/plan/intakes/3/arm", { id: 12, title: "Un tri", board: "p" });
}
const region = async () => { const m = await mount(IntakeRegion, { intakeKey: "intake:3" }); await settle(); return m; };

test("the load of the board is read once, when the region opens, and shown in the confirmation", async () => {
  serve();
  const { find } = await region();
  assert.equal(gateway.to("GET /api/plan/intakes/3/arming").length, 1);
  assert.match(find("[data-test=plan-arm-load]")!.textContent ?? "", /Produit.*4\/4 en cours/);
});

test("confirming arms the intake and asks the region to close", async () => {
  serve();
  const { find, emitted } = await region();
  find("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  await settle();
  assert.equal(gateway.to("POST /api/plan/intakes/3/arm").length, 1);
  assert.equal(emitted.close?.length, 1);
});

test("a refusal is told in the dialog, which stays open", async () => {
  serve();
  gateway.on("POST /api/plan/intakes/3/arm", () => { throw gateway.failure(409, "intake:3 a déjà sa carte : #7", "ARMED"); });
  const { find, emitted } = await region();
  find("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  await settle();
  assert.match(find("[role=alert]")!.textContent ?? "", /déjà sa carte/);
  assert.equal(emitted.close, undefined);
});

test("an intake still blocked is refused with the name of what blocks it, told in the dialog", async () => {
  serve();
  gateway.on("POST /api/plan/intakes/3/arm", () => { throw gateway.failure(409, "intake:3 attend intake:2 « Le cadre »", "BLOCKED"); });
  const { find, emitted } = await region();
  find("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  await settle();
  assert.match(find("[role=alert]")!.textContent ?? "", /attend .* « Le cadre »/);
  assert.equal(emitted.close, undefined);
});
