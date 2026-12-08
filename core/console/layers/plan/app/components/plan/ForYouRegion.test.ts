// « À armer pour vous » on the fake gateway (an intake of a feature is no tile in the default view, only in `yours`): the rows are the intakes the brick says are the caller's (`yours`), each with its feature, its board,
// its finished blockers and their handoff version; the arming opens from a row; nothing is filtered here.
import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { gateway, settle, startEach } from "../../../../../test/composable.ts";
import ForYouRegion from "./ForYouRegion.vue";

startEach(import.meta.url);

const blocker = (title: string, handoff: number) => ({ key: "intake:1", title, phase: "finished", holds: false, card: 212, handoff_type: handoff ? "remise" : "", handoff });
const intake = (n: number, title: string, more: Record<string, unknown> = {}) =>
  ({ key: `intake:${n}`, source: "idea", title, brief: "", board: "backend", group: "", type: "api", triage: "ready", reason: "", done_by: null, merged_into: "", card: null, horizon: "now", feature: "feature:1", addressee: "boris", created_at: "2026-12-01T10:00:00Z", created_by: "director", created_by_name: "director", frontier: true, ...more });
const feature = { key: "feature:1", title: "Écran Paiement", destination: "", horizon: "now", release: "", progress: {}, intakes: [], frontier: [] };

const API = intake(2, "API paiement", { blockers: [blocker("Maquette paiement", 3), { ...blocker("Parcours d'erreur", 0), key: "intake:4" }] });
function serve(yours: Record<string, unknown>[]) {
  gateway.on("GET /api/plan", { cut: { columns: "horizon", rows: "none", scope: "all" }, triage: [], yours, columns: [{ key: "now", tiles: [{ kind: "feature", feature }] }] });
  gateway.on("GET /api/plan/intakes/2/arming", { key: "intake:2", board: "backend", board_name: "Backend", capacity: 0, running: 0, queued: 0, full: false, paused: false, addressee: "boris", addressee_name: "Boris", runner_name: "desk", absent: "", received: [] });
  gateway.on("POST /api/plan/intakes/2/arm", { id: 12, title: "API paiement", board: "backend" });
}
const region = async () => { const m = await mount(ForYouRegion); await settle(); return m; };

test("424:C4 it lists the intakes the brick says are yours, with their feature, their board and the handoff of their blockers", async () => {
  serve([API]);
  const { find, findAll } = await region();
  const rows = findAll("[data-test=plan-foryou-row]");
  assert.equal(rows.length, 1);
  const text = rows[0]!.textContent ?? "";
  assert.match(text, /API paiement/);
  assert.match(text, /Écran Paiement/);
  assert.match(text, /backend/);
  assert.match(text, /Maquette paiement/);
  assert.match(text, /remise v3/);
  assert.match(text, /Parcours d'erreur/);
  assert.doesNotMatch(text, /remise v0/);
  assert.equal(find("[data-test=plan-foryou-count]")!.textContent?.trim(), "1");
});

test("424:C4 when nothing is yours the region says so and draws no row", async () => {
  serve([]);
  const { find, findAll } = await region();
  assert.equal(findAll("[data-test=plan-foryou-row]").length, 0);
  assert.match(find("[data-test=plan-foryou]")!.textContent ?? "", /Rien ne vous est adressé/);
});

test("arming from a row opens the arming of that intake and arms it on confirm", async () => {
  serve([API]);
  const { find } = await region();
  find("[data-test=plan-foryou-arm]")!.dispatchEvent(new Event("click", { bubbles: true }));
  await settle();
  assert.equal(gateway.to("GET /api/plan/intakes/2/arming").length, 1);
  find("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  await settle();
  assert.equal(gateway.to("POST /api/plan/intakes/2/arm").length, 1);
});
