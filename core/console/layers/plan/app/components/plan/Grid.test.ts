import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Grid from "./Grid.vue";

const intake = (n: number, title: string, more: Record<string, unknown> = {}) =>
  ({ key: `intake:${n}`, source: "idea", title, brief: "", board: "", group: "", type: "", triage: "ready", reason: "", done_by: null, merged_into: "", card: null, horizon: "", created_at: "2026-11-28T10:00:00Z", created_by: "director", created_by_name: "director", ...more });
const tile = (n: number, title: string, more: Record<string, unknown> = {}) => ({ kind: "intake", intake: intake(n, title, more) });
const columns = [
  { key: "now", tiles: [tile(1, "Premier"), tile(2, "Second")] },
  { key: "next", tiles: [] },
  { key: "later", tiles: [] },
  { key: "", tiles: [tile(3, "Libre")] },
];

test("the columns come in the order the plan gives, the empty ones in place, and the one for what has no horizon last", async () => {
  const { findAll } = await mount(Grid, { columns });
  const heads = findAll("[data-test=plan-column-head]").map((h) => `${h.firstChild?.textContent} ${h.querySelector("span")?.textContent}`);
  assert.deepEqual(heads, ["Maintenant 2", "Ensuite 0", "Plus tard 0", "Sans horizon 1"]);
  assert.deepEqual(findAll("[data-test=plan-column]").map((c) => c.querySelectorAll("[data-test=plan-tile]").length), [2, 0, 0, 1]);
});

test("a tile says its title and, for an issue, its number; it shows no emitted id", async () => {
  const { find } = await mount(Grid, { columns: [{ key: "now", tiles: [tile(1, "Le tableau", { source: "issue:acme/produit#12" })] }] });
  const text = find("[data-test=plan-tile]")!.textContent ?? "";
  assert.match(text, /Le tableau/);
  assert.match(text, /#12/);
  assert.doesNotMatch(text, /intake:1/);
});

test("choosing an horizon on a tile asks to place it there, after the last one of that column", async () => {
  const { findAll, emitted } = await mount(Grid, { columns });
  const select = findAll("[data-test=plan-tile-horizon]")[2] as HTMLSelectElement;
  select.value = "now";
  select.dispatchEvent(new Event("change"));
  assert.deepEqual(emitted.place, [["intake:3", "now", "intake:2"]]);
});

test("a tile dropped on a column asks to place it there", async () => {
  const { findAll, emitted } = await mount(Grid, { columns });
  const dropped = new Event("drop", { bubbles: true, cancelable: true });
  Object.assign(dropped, { dataTransfer: { getData: () => "intake:3" } });
  findAll("[data-test=plan-column]")[1]!.dispatchEvent(dropped);
  assert.deepEqual(emitted.place, [["intake:3", "next", ""]]);
});

const progress = (more: Record<string, unknown> = {}) => ({ card: 12, phase: "working", state: "framing", state_label: "Cadrage", column: "", word: "travaille", sub_done: 0, sub_failed: 0, sub_total: 0, ...more });
const live = (...tiles: ReturnType<typeof tile>[]) => ({ key: "live", live: true, tiles });
const armed = (n: number, title: string, more: Record<string, unknown> = {}) => tile(n, title, { card: 12, progress: progress(more) });

test("only a ready intake that has no card offers « Armer », and it asks to arm that one", async () => {
  const { findAll, emitted } = await mount(Grid, { columns: [{ key: "now", tiles: [tile(1, "Prête"), tile(2, "Floue", { triage: "unclear" }), tile(3, "Brute", { triage: "raw" })] }] });
  assert.equal(findAll("[data-test=plan-tile-arm]").length, 1);
  (findAll("[data-test=plan-tile-arm]")[0] as HTMLButtonElement).click();
  assert.deepEqual(emitted.arm, [["intake:1"]]);
});

test("the live column comes first, says it holds what was armed from the plan, and holds the armed intakes read-only with their card's state", async () => {
  const { findAll, find } = await mount(Grid, { columns: [live(armed(1, "Armée")), ...columns] });
  const first = findAll("[data-test=plan-column]")[0]!;
  assert.equal(first.querySelector("[data-test=plan-column-head]")!.firstChild?.textContent, "Armées depuis le plan");
  const armedTile = first.querySelector("[data-test=plan-tile]") as HTMLElement;
  assert.equal(armedTile.getAttribute("draggable"), "false");
  assert.equal(armedTile.querySelector("[data-test=plan-tile-horizon]"), null);
  assert.equal(armedTile.querySelector("[data-test=plan-tile-arm]"), null);
  assert.match(armedTile.querySelector("[data-test=plan-tile-progress]")!.textContent ?? "", /travaille/);
  assert.match(armedTile.querySelector("[data-test=plan-tile-progress]")!.textContent ?? "", /Cadrage/);
  assert.doesNotMatch(armedTile.textContent ?? "", /framing/, "the state's id is no word for a person");
  assert.match(first.querySelector("[data-test=plan-column-note]")!.textContent ?? "", /Les cartes créées sur un board n'y paraissent pas/);
  assert.equal(findAll("[data-test=plan-column-note]").length, 1);
  assert.ok(find("[data-test=plan-column]"));
});

test("the choices of horizon on a tile leave out the live column", async () => {
  const { findAll } = await mount(Grid, { columns: [live(armed(1, "Armée")), ...columns] });
  const options = [...(findAll("[data-test=plan-tile-horizon]")[0] as HTMLSelectElement).options].map((o) => o.value);
  assert.deepEqual(options, ["now", "next", "later", ""]);
});

test("nothing is dropped on the live column", async () => {
  const { findAll, emitted } = await mount(Grid, { columns: [live(), ...columns] });
  const dropped = new Event("drop", { bubbles: true, cancelable: true });
  Object.assign(dropped, { dataTransfer: { getData: () => "intake:3" } });
  findAll("[data-test=plan-column]")[0]!.dispatchEvent(dropped);
  assert.equal(emitted.place, undefined);
});

test("an armed intake says finished, failed or archived in the words of the reader, and a parent card its sub-cards", async () => {
  const { findAll } = await mount(Grid, { columns: [live(armed(1, "A", { phase: "finished" }), armed(2, "B", { phase: "failed" }), armed(3, "C", { phase: "archived" }), armed(4, "D", { sub_done: 2, sub_total: 5 }))] });
  const says = findAll("[data-test=plan-tile-progress]").map((p) => p.textContent ?? "");
  assert.match(says[0]!, /finie/);
  assert.match(says[1]!, /échouée/);
  assert.match(says[2]!, /archivée/);
  assert.match(says[3]!, /2\/5 sous-cartes/);
});

const feature = (n: number, title: string) => ({ kind: "feature", feature: { key: `feature:${n}`, title, destination: "Où ça mène", horizon: "now", intakes: [], progress: { total: 2, done: 1, failed: 0, working: 0, to_arm: 1 } } });

test("with no rows, a column holds features and free intakes as tiles, in the order the plan gives", async () => {
  const { findAll } = await mount(Grid, { columns: [{ key: "now", tiles: [feature(1, "Planifier"), tile(1, "Libre")] }, { key: "", tiles: [] }] });
  assert.deepEqual(findAll("[data-test=plan-column]")[0]!.querySelectorAll("[data-test=plan-feature]").length, 1);
  assert.deepEqual(findAll("[data-test=plan-column]")[0]!.querySelectorAll("[data-test=plan-tile]").length, 1);
});

test("with rows, a band per row holds the columns, each with the tiles of its row, and « Sans feature » comes last", async () => {
  const rows = [{ key: "feature:1", name: "Planifier", feature: feature(1, "Planifier").feature }, { key: "", name: "" }];
  const tiles = [{ ...tile(1, "Dedans"), row: "feature:1" }, { ...tile(2, "Dehors"), row: "" }];
  const { findAll } = await mount(Grid, { by: "feature", rows, columns: [{ key: "now", tiles }, { key: "", tiles: [] }] });
  const bands = findAll("[data-test=plan-row]");
  assert.deepEqual(bands.map((b) => b.querySelector("[data-test=plan-row-head]")!.textContent?.replace(/\s+/g, " ").trim()), ["Planifier 1/2 finies", "Sans feature"]);
  assert.deepEqual(bands.map((b) => [...b.querySelectorAll("[data-test=plan-tile]")].map((t) => t.getAttribute("data-tile"))), [["intake:1"], ["intake:2"]]);
  assert.equal(bands[0]!.querySelectorAll("[data-test=plan-column]").length, 2);
});

test("a row by board is « Sans board » when it has none", async () => {
  const { find } = await mount(Grid, { by: "board", rows: [{ key: "b1", name: "Debussy" }, { key: "", name: "" }], columns: [{ key: "now", tiles: [] }] });
  assert.match(find("[data-test=plan-row]:last-child [data-test=plan-row-head]")!.textContent ?? "", /Sans board/);
});

test("a feature dropped on a column asks to place it there, after the last feature", async () => {
  const cols = [{ key: "now", tiles: [feature(1, "A"), tile(1, "Libre")] }, { key: "next", tiles: [feature(2, "B")] }];
  const { findAll, emitted } = await mount(Grid, { columns: cols });
  const dropped = new Event("drop", { bubbles: true, cancelable: true });
  Object.assign(dropped, { dataTransfer: { getData: () => "feature:2" } });
  findAll("[data-test=plan-column]")[0]!.dispatchEvent(dropped);
  assert.deepEqual(emitted.place, [["feature:2", "now", "feature:1"]]);
});

const byRelease = [live(), { key: "release:1", tiles: [feature(1, "A"), tile(1, "Libre")] }, { key: "", tiles: [feature(2, "B")] }];
const releases = [{ key: "release:1", name: "1.0" }];

test("on the axis of releases the columns are the releases by name, then « Sans release », and a tile offers no horizon to choose", async () => {
  const { findAll } = await mount(Grid, { columns: byRelease, releases, axis: "release" });
  assert.deepEqual(findAll("[data-test=plan-column-head]").map((h) => h.firstChild?.textContent), ["Armées depuis le plan", "1.0", "Sans release"]);
  assert.equal(findAll("[data-test=plan-tile-horizon]").length, 0);
});

test("a feature dropped on a release column asks to file it there, and on « Sans release » to take it out", async () => {
  const { findAll, emitted } = await mount(Grid, { columns: byRelease, releases, axis: "release" });
  const drop = (key: string) => { const e = new Event("drop", { bubbles: true, cancelable: true }); Object.assign(e, { dataTransfer: { getData: () => key } }); return e; };
  findAll("[data-test=plan-column]")[1]!.dispatchEvent(drop("feature:2"));
  findAll("[data-test=plan-column]")[2]!.dispatchEvent(drop("feature:1"));
  assert.deepEqual(emitted.file, [["feature:2", "release:1"], ["feature:1", ""]]);
  assert.equal(emitted.place, undefined);
});

test("an intake dropped on a release column is not filed: only a feature has a release", async () => {
  const { findAll, emitted } = await mount(Grid, { columns: byRelease, releases, axis: "release" });
  const e = new Event("drop", { bubbles: true, cancelable: true });
  Object.assign(e, { dataTransfer: { getData: () => "intake:1" } });
  findAll("[data-test=plan-column]")[1]!.dispatchEvent(e);
  assert.equal(emitted.file, undefined);
  assert.equal(emitted.place, undefined);
});
