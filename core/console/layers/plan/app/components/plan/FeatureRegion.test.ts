// A feature's view on the fake gateway: it reads the plan scoped to the feature (`feature:3`), says its destination and its progress in
// intakes, lists its intakes with the state of their cards, and says so when the feature is not there.
import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { gateway, settle, startEach } from "../../../../../test/composable.ts";
import FeatureRegion from "./FeatureRegion.vue";

startEach(import.meta.url);

const intake = (n: number, title: string, more: Record<string, unknown> = {}) =>
  ({ key: `intake:${n}`, source: "idea", title, brief: "", board: "p", group: "", type: "", triage: "ready", reason: "", done_by: null, merged_into: "", card: null, horizon: "now", feature: "feature:3", created_at: "2026-11-28T10:00:00Z", created_by: "director", created_by_name: "director", ...more });
const progress = { card: 12, phase: "finished", state: "done", column: "", word: "fini", sub_done: 0, sub_failed: 0, sub_total: 0 };
const mine = [intake(1, "Fini", { card: 12, progress }), intake(2, "À armer")];
const FEATURE = { key: "feature:3", title: "Planifier", destination: "Le Directeur trie sans créer de carte.", horizon: "now", progress: { total: 2, done: 1, failed: 0, working: 0, to_arm: 1 }, intakes: mine };
const CUT = { columns: "horizon", rows: "none", scope: "feature:3" };

test("it reads the plan scoped to the feature and says its title, its destination and its progress in intakes", async () => {
  gateway.on("GET /api/plan", () => ({ cut: CUT, problem: "", triage: [], feature: FEATURE, columns: [{ key: "live", live: true, tiles: [{ kind: "intake", intake: mine[0] }] }, { key: "now", tiles: [{ kind: "intake", intake: mine[1] }] }, { key: "", tiles: [] }] }));
  const { find, findAll } = await mount(FeatureRegion, { featureKey: "feature:3" });
  await settle();
  assert.deepEqual(gateway.to("GET /api/plan")[0]!.query, CUT);
  assert.match(find("[data-test=plan-feature-head]")!.textContent ?? "", /Planifier/);
  assert.match(find("[data-test=plan-feature-destination]")!.textContent ?? "", /Le Directeur trie sans créer de carte/);
  assert.match(find("[data-test=plan-feature-progress]")!.textContent ?? "", /1\/2 finies/);
  assert.deepEqual(findAll("[data-test=plan-tile]").map((t) => t.getAttribute("data-tile")), ["intake:1", "intake:2"]);
  assert.equal(gateway.calls.some((c) => c.path.startsWith("/api/cards")), false);
});

test("a feature that is not there is said, with the way back to the road", async () => {
  gateway.on("GET /api/plan", () => { throw gateway.failure(404, "pas de feature 'feature:9'"); });
  const { find } = await mount(FeatureRegion, { featureKey: "feature:9" });
  await settle();
  assert.match(find("[data-test=plan-feature-missing]")!.textContent ?? "", /n'existe pas/);
  assert.ok(find("[data-test=plan-feature-back]"));
});

test("a feature with no intake says so", async () => {
  gateway.on("GET /api/plan", () => ({ cut: CUT, problem: "", triage: [], feature: { ...FEATURE, intakes: [], progress: { total: 0, done: 0, failed: 0, working: 0, to_arm: 0 } }, columns: [{ key: "now", tiles: [] }] }));
  const { find } = await mount(FeatureRegion, { featureKey: "feature:3" });
  await settle();
  assert.match(find("[data-test=plan-feature-none]")!.textContent ?? "", /Aucune entrée rattachée/);
});
