import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { inLanguage } from "../../../../../test/i18n.ts";
import { gateway, settle, startEach } from "../../../../../test/composable.ts";
import RoadmapRegion from "./RoadmapRegion.vue";

startEach(import.meta.url);

const intake = (n: number, title: string, horizon = "") =>
  ({ key: `intake:${n}`, source: "idea", title, brief: "", board: "", group: "", type: "", triage: "ready", reason: "", done_by: null, merged_into: "", card: null, horizon, created_at: "2026-11-28T10:00:00Z", created_by: "director", created_by_name: "director" });
const CUT = { columns: "horizon", rows: "none", scope: "all", boards: [] as string[] };

function serve(intakes: ReturnType<typeof intake>[], problem = "") {
  const view = () => ({ cut: CUT, problem, triage: [], columns: ["now", "next", "later", ""].map((key) => ({ key, tiles: intakes.filter((i) => i.horizon === key).map((i) => ({ kind: "intake", intake: i })) })) });
  gateway.on("GET /api/plan", view);
  gateway.on("POST /api/plan/changes", (call: { body?: unknown }) => {
    const { key, change } = call.body as { key: string; change: { horizon: string } };
    const at = intakes.find((i) => i.key === key)!;
    const before = { kind: "placed", horizon: at.horizon, after: "" };
    at.horizon = change.horizon;
    return { key, before, after: change };
  });
}
const region = async () => { const m = await mount(RoadmapRegion, { cut: CUT }); await settle(); return m; };

test("it draws the horizons in columns with what the plan holds in each, and asks nothing of the cards", async () => {
  serve([intake(1, "Premier", "now"), intake(2, "Libre")]);
  const { findAll } = await region();
  assert.deepEqual(findAll("[data-test=plan-column]").map((c) => c.querySelectorAll("[data-test=plan-tile]").length), [1, 0, 0, 1]);
  assert.deepEqual(gateway.to("GET /api/plan")[0]!.query, { columns: "horizon", rows: "none", scope: "all" });
  assert.equal(gateway.calls.some((c) => c.path.startsWith("/api/cards")), false);
});

test("placing an intake sends the placement, reads the plan again, and the tile is in its new column", async () => {
  serve([intake(1, "Premier", "now")]);
  const { find, findAll } = await region();
  const select = find("[data-test=plan-tile-horizon]") as HTMLSelectElement;
  select.value = "next";
  select.dispatchEvent(new Event("change"));
  await settle();
  assert.deepEqual(gateway.to("POST /api/plan/changes")[0]!.body, { key: "intake:1", change: { kind: "placed", horizon: "next", after: "" } });
  assert.deepEqual(findAll("[data-test=plan-column]").map((c) => c.querySelectorAll("[data-test=plan-tile]").length), [0, 1, 0, 0]);
});

test("a file of horizons that does not read is said, the last valid definition standing", async () => {
  serve([], "`horizons` est une liste non vide de noms");
  const { find } = await region();
  assert.match(find("[data-test=plan-road-problem]")!.textContent ?? "", /liste non vide/);
  assert.ok(find("[data-test=plan-grid]"));
});

test("a refusal of the plan is told, and the tile stays where it was", async () => {
  serve([intake(1, "Premier", "now")]);
  gateway.on("POST /api/plan/changes", () => { throw gateway.failure(422, "horizon inconnu : 'x'"); });
  const { find, findAll } = await region();
  const select = find("[data-test=plan-tile-horizon]") as HTMLSelectElement;
  select.value = "next";
  select.dispatchEvent(new Event("change"));
  await settle();
  assert.match(find("[data-test=plan-failure]")!.textContent ?? "", /horizon inconnu/);
  assert.equal(findAll("[data-test=plan-column]")[0]!.querySelectorAll("[data-test=plan-tile]").length, 1);
});

test("arming a ready tile asks for the board's load only then, arms it, and the tile moves to the live column read-only", async () => {
  const ready = intake(1, "Prête", "now");
  const card = { card: 12, phase: "working", state: "framing", column: "", word: "travaille", sub_done: 0, sub_failed: 0, sub_total: 0 };
  let armed = false;
  const view = () => ({ cut: CUT, problem: "", triage: [], columns: [
    { key: "live", live: true, tiles: armed ? [{ kind: "intake", intake: { ...ready, card: 12, progress: card } }] : [] },
    { key: "now", tiles: armed ? [] : [{ kind: "intake", intake: ready }] }, { key: "", tiles: [] },
  ] });
  gateway.on("GET /api/plan", view);
  gateway.on("GET /api/plan/intakes/1/arming", { key: "intake:1", board: "p", board_name: "Produit", capacity: 0, running: 0, queued: 0, full: false, paused: false, addressee: "", addressee_name: "", runner_name: "", absent: "", received: [] });
  gateway.on("POST /api/plan/intakes/1/arm", () => { armed = true; return { id: 12, title: "Prête", board: "p" }; });
  const { find, findAll } = await region();
  assert.equal(gateway.to("GET /api/plan/intakes/1/arming").length, 0);
  (find("[data-test=plan-tile-arm]") as HTMLButtonElement).click();
  await settle();
  assert.equal(gateway.to("GET /api/plan/intakes/1/arming").length, 1);
  find("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  await settle();
  assert.equal(gateway.to("POST /api/plan/intakes/1/arm").length, 1);
  assert.equal(find("form"), null);
  const live = findAll("[data-test=plan-column]")[0]!;
  assert.equal(live.querySelectorAll("[data-test=plan-tile]").length, 1);
  assert.equal(live.querySelector("[data-test=plan-tile-horizon]"), null);
});

const FEATURE = { key: "feature:1", title: "Planifier", destination: "Où ça mène", horizon: "", intakes: [], progress: { total: 5, done: 3, failed: 0, working: 1, to_arm: 1 } };

test("it offers the three groupings as links, reads the cut the address asks, and draws a band per row", async () => {
  const by = { columns: "horizon", rows: "feature", scope: "all", boards: [] as string[] };
  gateway.on("GET /api/plan", () => ({
    cut: by, problem: "", triage: [], rows: [{ key: "feature:1", name: "Planifier", feature: FEATURE }, { key: "" }],
    columns: [{ key: "now", tiles: [{ kind: "intake", intake: { ...intake(1, "Dedans", "now"), feature: "feature:1" }, row: "feature:1" }] }, { key: "", tiles: [] }],
  }));
  const { find, findAll } = await mount(RoadmapRegion, { cut: by });
  await settle();
  assert.deepEqual(gateway.to("GET /api/plan")[0]!.query, { columns: "horizon", rows: "feature", scope: "all" });
  assert.deepEqual(findAll("[data-test=plan-cut]").map((a) => [a.textContent?.trim(), a.getAttribute("aria-current")]), [["Sans regroupement", null], ["Par feature", "true"], ["Par board", null]]);
  assert.equal(findAll("[data-test=plan-row]").length, 2);
  assert.match(find("[data-test=plan-row-head]")!.textContent ?? "", /3\/5 finies, 1 en cours/);
});

test("dragging a feature to another horizon sends its placement, and what it holds goes with it", async () => {
  let at = "";
  gateway.on("GET /api/plan", () => ({ cut: CUT, problem: "", triage: [], columns: ["now", "next", "later", ""].map((key) => ({ key, tiles: key === at ? [{ kind: "feature", feature: { ...FEATURE, horizon: at } }] : [] })) }));
  gateway.on("POST /api/plan/changes", (call: { body?: unknown }) => { at = (call.body as { change: { horizon: string } }).change.horizon; return { key: "feature:1", before: { kind: "placed", horizon: "", after: "" }, after: {} }; });
  const { findAll } = await region();
  const dropped = new Event("drop", { bubbles: true, cancelable: true });
  Object.assign(dropped, { dataTransfer: { getData: () => "feature:1" } });
  findAll("[data-test=plan-column]")[0]!.dispatchEvent(dropped);
  await settle();
  assert.deepEqual(gateway.to("POST /api/plan/changes")[0]!.body, { key: "feature:1", change: { kind: "placed", horizon: "now", after: "" } });
  assert.equal(findAll("[data-test=plan-column]")[0]!.querySelectorAll("[data-test=plan-feature]").length, 1);
});

test("the road offers its axes of columns as links, and a feature dropped on a release is filed there, with its undo", async () => {
  const cut = { columns: "release", rows: "none", scope: "all", boards: [] as string[] };
  const feature = { kind: "feature", feature: { key: "feature:1", title: "Planifier", destination: "", horizon: "", release: "", intakes: [], progress: { total: 0, done: 0, failed: 0, working: 0, to_arm: 0 } } };
  gateway.on("GET /api/plan", () => ({ cut, problem: "", triage: [], releases: [{ key: "release:1", name: "1.0", date: "", horizon: "", state: "open", features: [], delivered_at: "", delivered_by: "", delivered_by_name: "", progress: { total: 0, done: 0, failed: 0, working: 0, to_arm: 0 } }], columns: [{ key: "live", live: true, tiles: [] }, { key: "release:1", tiles: [] }, { key: "", tiles: [feature] }] }));
  gateway.on("GET /api/director", () => ({ director: true, login: "", asks: "key", instance: "", language: "fr" }));
  gateway.on("POST /api/plan/changes", (call: { body?: unknown }) => ({ key: "feature:1", before: { kind: "filed", release: "", horizon: "", after: "" }, after: (call.body as { change: unknown }).change }));
  const { findAll } = await mount(RoadmapRegion, { cut });
  await settle();
  assert.deepEqual(findAll("[data-test=plan-column]").map((c) => c.querySelector("[data-test=plan-column-head]")!.firstChild?.textContent), ["Armées depuis le plan", "1.0", "Sans release"]);
  assert.equal(findAll("[data-test=plan-axis]").length, 2);
  const e = new Event("drop", { bubbles: true, cancelable: true });
  Object.assign(e, { dataTransfer: { getData: () => "feature:1" } });
  findAll("[data-test=plan-column]")[1]!.dispatchEvent(e);
  await settle();
  assert.deepEqual(gateway.to("POST /api/plan/changes")[0]!.body, { key: "feature:1", change: { kind: "filed", release: "release:1" } });
});

test("491:C4 limited to boards, the road asks them, the releases' region too, and the links of cut keep them", async () => {
  const limited = { ...CUT, columns: "release", boards: ["b1", "b2"] };
  gateway.on("GET /api/plan", () => ({ cut: limited, problem: "", triage: [], releases: [], columns: [{ key: "", tiles: [] }] }));
  const { findAll } = await mount(RoadmapRegion, { cut: limited });
  await settle();
  const asked = gateway.to("GET /api/plan").map((c) => c.query?.board);
  assert.ok(asked.length >= 1 && asked.every((b) => b === "b1,b2"), JSON.stringify(asked));
  for (const a of [...findAll("[data-test=plan-cut]"), ...findAll("[data-test=plan-axis]")]) assert.match(a.getAttribute("href") ?? "", /board=b1%2Cb2/);
});

test("a tile's board carries the mark of the board's own file, and its id is copied, never read", async () => {
  gateway.on("GET /api/boards", { boards: [{ id: "fnmcdm", name: "Boutique", icon: "store", color: "teal", problem: "", post: false, types: [] }] });
  serve([{ ...intake(1, "Premier", "now"), board: "fnmcdm", board_name: "Boutique" } as ReturnType<typeof intake>]);
  const { find } = await region();
  assert.equal(find("[data-test=plan-tile-board] .mark")!.getAttribute("data-tint"), "teal");
  assert.doesNotMatch(find("[data-test=plan-road]")!.textContent ?? "", /fnmcdm/);
});

const RELEASES = { columns: "release", rows: "none", scope: "all", boards: [] as string[] };
const byRelease = { cut: RELEASES, problem: "", triage: [], releases: [{ key: "release:1", name: "2.4", date: "", horizon: "", state: "open", features: [], delivered_at: "", delivered_by: "", delivered_by_name: "", progress: { total: 0, done: 0, failed: 0, working: 0, to_arm: 0 } }], columns: [{ key: "live", live: true, tiles: [] }, { key: "release:1", tiles: [] }, { key: "", tiles: [{ kind: "intake", intake: intake(1, "Premier") }] }] };
const said = (findAll: (s: string) => Element[], name: string) => findAll(`[data-test=${name}]`).map((e) => (name === "plan-column-head" ? e.firstChild : e)!.textContent?.trim());

test("from one cut to the other, the grid keeps the axis and the columns of the answer it draws, dimmed, until the new one comes", async () => {
  serve([intake(1, "Premier", "now")]);
  const m = await region();
  const grid = () => m.find("[data-test=plan-grid]")!;
  assert.equal(grid().getAttribute("aria-busy"), "false");
  let answer!: (view: unknown) => void;
  gateway.on("GET /api/plan", () => new Promise((r) => { answer = r; }));
  // the read's key changed: as in Nuxt, `data` is the old key's until the new one answers
  await m.set({ cut: RELEASES });
  await settle();
  assert.deepEqual(said(m.findAll, "plan-column-head"), ["Maintenant", "Ensuite", "Plus tard", "Sans horizon"], "no horizon's id under the axis of releases");
  assert.equal(grid().getAttribute("aria-busy"), "true");
  assert.equal(m.find("[data-test=plan-releases]"), null);
  answer(byRelease);
  await settle();
  assert.deepEqual(said(m.findAll, "plan-column-head"), ["Armées depuis le plan", "2.4", "Sans release"]);
  assert.equal(grid().getAttribute("aria-busy"), "false");
});

test("the hint is the axis's: an intake goes from one horizon to the other, a feature into a release", async () => {
  for (const [language, horizon, release] of [["fr", /d'un horizon à l'autre, ou choisissez son horizon sur sa tuile/, /^Glissez une feature dans une release pour l'y ranger/], ["en", /on its tile/, /^Drag a feature into a release/]] as const) {
    await inLanguage(language, async () => {
      serve([intake(1, "Premier", "now")]);
      const hint = async (cut: typeof CUT) => { const m = await mount(RoadmapRegion, { cut }); await settle(); const text = m.find("[data-test=plan-road-hint]")!.textContent ?? ""; m.unmount(); return text; };
      assert.match(await hint(CUT), horizon);
      gateway.on("GET /api/plan", byRelease);
      assert.match(await hint(RELEASES), release);
      assert.doesNotMatch(await hint(RELEASES), /carte|card/);
    });
  }
});

test("each row of links says what it cuts, before it and as its accessible name", async () => {
  for (const [language, labels] of [["fr", ["Lignes :", "Colonnes :"]], ["en", ["Rows:", "Columns:"]]] as const) {
    await inLanguage(language, async () => {
      serve([intake(1, "Premier", "now")]);
      const { find } = await region();
      const named = ["plan-cuts", "plan-axes"].map((x) => { const nav = find(`[data-test=${x}]`)!; return nav.querySelector(`#${nav.getAttribute("aria-labelledby")}`)?.textContent; });
      assert.deepEqual(named, labels);
    });
  }
});
