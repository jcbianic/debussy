import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { gateway, nuxt, settle, startEach } from "../../../../../test/composable.ts";
import FeatureRegion from "./FeatureRegion.vue";

startEach(import.meta.url);

const intake = (n: number, title: string, more: Record<string, unknown> = {}) =>
  ({ key: `intake:${n}`, source: "idea", title, brief: "", board: "p", group: "", type: "", triage: "ready", reason: "", done_by: null, merged_into: "", card: null, horizon: "now", feature: "feature:3", created_at: "2026-11-28T10:00:00Z", created_by: "director", created_by_name: "director", ...more });
const progress = { card: 12, phase: "finished", state: "done", column: "", word: "fini", sub_done: 0, sub_failed: 0, sub_total: 0 };
const mine = [intake(1, "Fini", { card: 12, progress }), intake(2, "À armer")];
const FEATURE = { key: "feature:3", title: "Planifier", destination: "Le Directeur trie sans créer de carte.", horizon: "now", progress: { total: 2, done: 1, failed: 0, working: 0, to_arm: 1 }, intakes: mine };
const CUT = { columns: "horizon", rows: "none", scope: "feature:3" };

test("it reads the plan scoped to the feature and says its destination and its intakes, and leaves its title and its progress to the page's header", async () => {
  gateway.on("GET /api/plan", () => ({ cut: CUT, problem: "", triage: [], feature: FEATURE, columns: [{ key: "live", live: true, tiles: [{ kind: "intake", intake: mine[0] }] }, { key: "now", tiles: [{ kind: "intake", intake: mine[1] }] }, { key: "", tiles: [] }] }));
  const { find, findAll } = await mount(FeatureRegion, { featureKey: "feature:3" });
  await settle();
  assert.deepEqual(gateway.to("GET /api/plan")[0]!.query, CUT);
  assert.match(find("[data-test=plan-feature-destination]")!.textContent ?? "", /Le Directeur trie sans créer de carte/);
  assert.doesNotMatch(findAll("h1, h2, h3").map((h) => h.textContent).join(), /Planifier/);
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

const blocked = intake(4, "Attend", { blocked: true, blockers: [{ key: "intake:2", title: "À armer", phase: "", holds: true }] });
const withFrontier = { ...FEATURE, intakes: [mine[1], blocked], frontier: ["intake:2"], progress: { total: 2, done: 0, failed: 0, working: 0, to_arm: 2 } };
const serveFrontier = () => gateway.on("GET /api/plan", () => ({ cut: CUT, problem: "", triage: [], feature: withFrontier, columns: [{ key: "now", tiles: withFrontier.intakes.map((i) => ({ kind: "intake", intake: i })) }] }));

test("an intake is drawn once: what can be armed now says so and has the one « Armer », a blocked one has neither", async () => {
  serveFrontier();
  const { find, findAll } = await mount(FeatureRegion, { featureKey: "feature:3" });
  await settle();
  const tiles = findAll("[data-test=plan-tile]");
  assert.deepEqual(tiles.map((t) => [t.getAttribute("data-tile"), !!t.querySelector("[data-test=plan-tile-armable]"), !!t.querySelector("[data-test=plan-tile-arm]")]), [["intake:2", true, true], ["intake:4", false, false]]);
  assert.match(tiles[1]!.textContent ?? "", /bloquée par À armer/);
  assert.equal(find("[data-test=plan-featureview]")!.textContent?.match(/armable maintenant/g)?.length, 1);
});

test("two intakes that can be armed give two « Armer », one each", async () => {
  const both = [mine[1]!, intake(5, "Aussi")];
  gateway.on("GET /api/plan", () => ({ cut: CUT, problem: "", triage: [], feature: { ...FEATURE, intakes: both, frontier: ["intake:2", "intake:5"] }, columns: [] }));
  const { findAll } = await mount(FeatureRegion, { featureKey: "feature:3" });
  await settle();
  assert.equal(findAll("button").filter((b) => b.textContent?.trim() === "Armer").length, 2);
});

test("saying « bloquée par » sends the whole set of blockers and reads the plan again", async () => {
  serveFrontier();
  gateway.on("POST /api/plan/changes", { key: "intake:4", before: { kind: "blocked", by: [] }, after: { kind: "blocked", by: [] } });
  const { findAll } = await mount(FeatureRegion, { featureKey: "feature:3" });
  await settle();
  const tile = findAll("[data-test=plan-tile]").find((t) => t.getAttribute("data-tile") === "intake:4")!;
  (tile.querySelector("[data-test=plan-blocker-remove]") as HTMLElement).click();
  await settle();
  assert.deepEqual(gateway.to("POST /api/plan/changes")[0]!.body, { key: "intake:4", change: { kind: "blocked", by: [] } });
  assert.ok(gateway.to("GET /api/plan").length >= 2);
});

test("633:C5 a blocker refused is a toast that says so, the why under it", async () => {
  serveFrontier();
  gateway.on("POST /api/plan/changes", () => { throw gateway.failure(409, "un cycle", "CYCLE"); });
  const { findAll } = await mount(FeatureRegion, { featureKey: "feature:3" });
  await settle();
  const tile = findAll("[data-test=plan-tile]").find((t) => t.getAttribute("data-tile") === "intake:4")!;
  (tile.querySelector("[data-test=plan-blocker-remove]") as HTMLElement).click();
  await settle();
  assert.deepEqual(nuxt.toasts.map((t) => [t.title, t.description, t.color]), [["Blocage refusé", "un cycle", "error"]]);
});
