import { test } from "node:test";
import assert from "node:assert/strict";
import { h } from "vue";
import { mount } from "../../../../../test/mount.ts";
import { grammar } from "../../test/grammar.ts";
import { boardSettings } from "../../utils/boardSettings.ts";
import Settings from "./Settings.vue";

// The guard (card 242, criterion 1): a table the grammar gains and no section shows fails the first test below; a key the grammar gains and no section shows
// fails the second, unless it is listed in PENDING. PENDING only shrinks: a key it lists that a section shows fails the third, and is to be removed from it.
// Names in the grammar are those of the tables without their brackets (`types.artifacts`); a key's `data-key` is `<table>.<key>`.
const PENDING: Record<string, string[]> = {
  "board": ["project", "guide"],
  "states": ["sort", "steward_after", "steward_relieve_after", "recruits", "produces", "project_status"],
  "types": ["from"],
  "types.artifacts": ["skill", "default", "contract", "plan", "findings", "walkthrough", "handoff", "publish", "cite"],
  "types.journal": ["answers"],
  "watch": ["silent"],
  "presets": ["capacity"],
  "presets.paused": ["states"],
};

// A table of the grammar the console shows no section for yet (`targets.usual`, card 260): it leaves the test's expectations, and leaves this list when a section shows it.
const PENDING_TABLES = ["targets.usual", "team.architect", "lots"];   // `lots` (card 598, T2): the lot steward's post, which no section of the settings shows yet

// A table whose keys are not the grammar's: those of `presets.states` are the ids of the board's states (`build` is the docstring example's), as on the Python side (EXEMPT).
const EXEMPT = ["presets.states", "targets.usual"];

const view = (more = {}) => ({ id: "b", name: "B", post: false, problem: "", states: [{ id: "todo", label: "À faire", sources: null, when: "", demandable: [], end: "", fold: false, start: true, steward: null }, { id: "ship", label: "Livrée", sources: ["todo"], when: "artifact = pr", demandable: ["spec"], end: "success", fold: true, start: false, steward: { function: "stage-steward", agent: "w", agent_name: "W" } }], columns: [{ id: "next", label: "Prochain", states: ["todo"], drain: false }], state_capacity: {}, state_pause: {}, artifacts_first: [{ type: "a", origin: "board" }], types: [{ id: "t", label: "T", birth: "", handler: { function: "handler", agent: "w", agent_name: "W" }, states: ["todo"], artifacts: [{ id: "a", label: "A", group: "G", form: "server", optional: true, interactive: "optional", recipe: "p", skill: "", axes: { device: ["desktop"] }, default: {}, description: "", index: 0, gates: [] }], decisions: [{ id: "go", label: "Go", on: ["a"], options: [{ id: "y", label: "Oui", green: true, note: false }] }], journal: [{ id: "q", label: "Q", by: "session", answers: "" }] }], repositories: [{ id: "app", repository: "acme/app", role: "", default: true, product: false }], recipes: [{ id: "p", label: "P", argv: ["pnpm", "e2e"], cwd: "", repository: "", ready: 0, skill: "", cited_by: [] }], capacity: 2, paused: false, preset: "calm", modified: false, routines: [{ id: "r", label: "R", every: 60, type: "", title: "T", brief: "", quota: "", places: 0, empty: false }], presets: [{ id: "calm", label: "Calme" }], issues: [], lots: [], tests: [{ id: "unit", argv: ["pnpm", "test"], cwd: "core", heavy: true }, { id: "lint", argv: ["pnpm", "lint"], cwd: "", heavy: false }], targets: [{ measure: "cost", on: "t", value: 8 }, { measure: "lead", on: "t", value: 86400 }, { measure: "stay", on: "todo", value: 900 }], split_parent: "t", is_self: false, activity: { first: "awaits", late: 0 }, watch: { steward: { function: "task-steward", agent: "w", agent_name: "W" }, pool: 3, stalled: 30, tries: 2 }, ...more });
const detail = (board = {}) => ({ board: view(board), clones: [] }) as never;

// A board with nothing but a name and a state, and a rich one (types with artifacts, repositories, recipes, routines, presets, tests: lines written by hand).
const MINIMAL = { board: 1, "board.name": 2, "states[0]": 4 };
const RICH = {
  ...MINIMAL, "states[1]": 8, "columns[0]": 12, "types[0]": 16, "types[0].artifacts[0]": 20, "types[0].decisions[0]": 26, "types[0].journal[0]": 32, "types[1]": 36, "types[1].artifacts[0]": 40,
  activity: 44, "activity.late": 45, watch: 47, "watch.pool": 48, split: 50, "split.parent": 51, targets: 53, "targets.stay": 54, "routines[0]": 56, "routines[0].when": 60,
  "repositories[0]": 63, "repositories[1]": 68, "recipes[0]": 72, "presets[0]": 78, "presets[0].states": 82, "presets[0].paused": 85, "test[0]": 88, "test[1]": 93,
};
const sections = async (places: Record<string, number>, board = {}) => {
  const families = boardSettings(detail(board), places, [], []);
  const m = await mount(Settings, { detail: detail(board), families, places, linked: true, recruits: [], routines: [] });
  return { ...m, sections: m.findAll("[data-grammar]") };
};
const tables = (el: Element) => (el.getAttribute("data-grammar") ?? "").split(" ").filter(Boolean).map((t) => t.replace(/[[\]]/g, ""));
const named = [...grammar.keys()].map((t) => t.replace(/[[\]]/g, "")).filter((t) => !PENDING_TABLES.includes(t));

test("every table of the grammar has its section, declared only where the file says so: on a board with a name and a state", async () => {
  const { sections: found } = await sections(MINIMAL);
  const shown = new Map(found.flatMap((s) => tables(s).map((t) => [t, s.getAttribute("data-declared")] as const)));
  assert.deepEqual([...shown.keys()].sort(), [...named].sort());
  assert.deepEqual([...shown].filter(([, declared]) => declared === "true").map(([t]) => t).sort(), ["board", "states"]);
});

test("no section claims a table the grammar does not have", async () => {
  const { sections: found } = await sections(RICH);
  assert.deepEqual(found.flatMap(tables).filter((t) => !named.includes(t)), []);
});

test("every key of the grammar is shown in its section on a rich board, but those still pending", async () => {
  const { find } = await sections(RICH);
  const missing = [...grammar].flatMap(([table, keys]) => {
    const name = table.replace(/[[\]]/g, "");
    if (EXEMPT.includes(name) || PENDING_TABLES.includes(name)) return [];
    return [...keys].filter((k) => !(PENDING[name] ?? []).includes(k) && !find(`[data-grammar~="${table}"] [data-key="${name}.${k}"], [data-grammar~="${name}"] [data-key="${name}.${k}"]`)).map((k) => `${name}.${k}`);
  });
  assert.deepEqual(missing, []);
});

test("a key still pending that a section shows is to be removed from PENDING: the list only shrinks", async () => {
  const { find } = await sections(RICH);
  const shown = Object.entries(PENDING).flatMap(([name, keys]) => keys.filter((k) => find(`[data-key="${name}.${k}"]`)).map((k) => `${name}.${k}`));
  assert.deepEqual(shown, []);
  assert.deepEqual(Object.keys(PENDING).filter((n) => !named.includes(n)), []);
  for (const [name, keys] of Object.entries(PENDING)) {
    const table = [...grammar].find(([t]) => t.replace(/[[\]]/g, "") === name)![1];
    assert.deepEqual(keys.filter((k) => !table.has(k)), [], name);
  }
});

test("a family the file does not declare says what its default does; a declared one gives the lines of its entries", async () => {
  const { find, findAll } = await sections(RICH);
  assert.match(find("[data-test=board-settings-targets]")!.textContent!, /Aucune cible|53|ligne 53/);
  assert.deepEqual(findAll("[data-test=board-settings-test] [data-test=board-setting-reveal]").map((b) => b.textContent!.trim()), ["L88", "L93"]);
  const none = await sections(MINIMAL);
  assert.match(none.find("[data-test=board-settings-watch] [data-test=board-settings-none]")!.textContent!, /non déclaré.*Aucune veille/);
  // `debussy test` runs Debussy's own steps in a checkout of Debussy: "nothing to run" would be false there
  assert.match(none.find("[data-test=board-settings-test] [data-test=board-settings-none]")!.textContent!, /dépôt de Debussy.*étapes de Debussy.*ailleurs, rien/);
});

test("a line is revealed only while the editor shows this file; a click on it says which", async () => {
  const families = boardSettings(detail(), RICH, [], []);
  const { find, set, emitted } = await mount(Settings, { detail: detail(), families, places: RICH, linked: true, recruits: [], routines: [] });
  (find("[data-test=board-settings-test] [data-test=board-setting-reveal]") as HTMLElement).click();
  assert.deepEqual(emitted.reveal, [[88]]);
  await set({ linked: false });
  assert.equal(find("[data-test=board-settings-test] [data-test=board-setting-reveal]"), null);
  assert.match(find("[data-test=board-settings-test]")!.textContent!, /L88/);
});

test("a tile brings its section to the screen, even folded", async () => {
  const { find, unmount } = await sections(RICH);
  assert.equal(find("[data-test=board-settings-watch]")!.getAttribute("data-open"), null);   // folded by default
  (find("[data-test=board-tile-watch]") as HTMLElement).click();
  await new Promise((r) => setTimeout(r, 0));
  assert.equal(find("[data-test=board-settings-watch]")!.getAttribute("data-open"), "true");
  (find("[data-test=board-settings-watch] .board-fold__head") as HTMLElement).click();   // and the head folds it again
  await new Promise((r) => setTimeout(r, 0));
  assert.equal(find("[data-test=board-settings-watch]")!.getAttribute("data-open"), null);
  unmount();
});

test("the routines of this machine are the page's: the switch of a routine is read in them, and its hold is said", async () => {
  const live = [{ routine: view().routines[0], on: false, card: 0, last_at: "", next_at: "", held: "off" as const, why: "coupée" }];
  const families = boardSettings(detail(), RICH, [], live);
  const { find } = await mount(Settings, { detail: detail(), families, places: RICH, linked: true, recruits: [], routines: live });
  assert.match(find("[data-test=board-settings-routines] [data-test=board-routine-switch]")!.textContent!, /coupée sur cette machine/);
  assert.equal(families.find((f) => f.id === "routines")!.status, "warn");
});

test("the clones and the groups of issues act, so the page lends them: the clones sit in the section Dépôts, the groups in their own", async () => {
  const families = boardSettings(detail(), RICH, [], []);
  const { find } = await mount(Settings, { detail: detail(), families, places: RICH, linked: true, recruits: [], routines: [] }, { clones: () => h("p", { "data-test": "lent-clones" }, "c"), groups: () => h("p", { "data-test": "lent-groups" }, "g") });
  assert.ok(find("[data-test=board-settings-repositories] [data-test=lent-clones]"));
  assert.ok(find("[data-test=board-settings-groups] [data-test=lent-groups]"));
});

test("568:C6 the lots act too, so the page lends them: they sit in their own section, beside the groups", async () => {
  const families = boardSettings(detail(), RICH, [], []);
  const { find } = await mount(Settings, { detail: detail(), families, places: RICH, linked: true, recruits: [], routines: [] }, { lots: () => h("p", { "data-test": "lent-lots" }, "l") });
  assert.ok(find("[data-test=board-settings-lots] [data-test=lent-lots]"));
});

test("the sections Dépôts, Recettes and Presets say the view: a repository, a recipe, this machine's pace and the file's presets", async () => {
  const { find } = await sections(RICH);
  assert.match(find("[data-test=board-settings-repositories]")!.textContent!, /acme\/app/);
  assert.match(find("[data-test=board-settings-recipes]")!.textContent!, /pnpm e2e/);
  assert.match(find("[data-test=board-settings-presets] [data-test=board-pace-preset]")!.textContent!, /Calme/);
  const none = await sections(MINIMAL, { presets: [] });
  assert.ok(none.find("[data-test=board-settings-presets] [data-test=board-pace-capacity]"), "this machine's pace is said even when the file declares no preset");
});

test("a post's board shows its section Identité alone: no grid, no contents, no other section", async () => {
  const d = detail({ post: true, model: "poste" });
  const families = boardSettings(d, MINIMAL, [], []);
  const { find, findAll } = await mount(Settings, { detail: d, families, places: MINIMAL, linked: false, recruits: [], routines: [] });
  assert.deepEqual(findAll("[data-grammar]").map((s) => s.getAttribute("data-test")), ["board-settings-board"]);
  assert.equal(find("[data-test=board-grid]"), null);
  assert.equal(find("[data-test=board-toc]"), null);
  assert.match(find("[data-test=board-settings-board]")!.textContent!, /poste/);
  assert.equal(find("[data-test=board-settings-board]")!.getAttribute("data-open"), "true", "the page is that section: it is open, not folded behind a click");
});

test("an unreadable board keeps what the ledger knows, with no link into the file: its pace, its groups, its clones", async () => {
  const d = detail({ problem: "decisions : se déclare dans un type de carte", states: [], columns: [], repositories: [], recipes: [], routines: [], presets: [], watch: null, issues: [{ id: "backlog" }] });
  const families = boardSettings(d, null, [], []);
  const { find, findAll } = await mount(Settings, { detail: d, families, places: null, linked: false, recruits: [], routines: [] }, { clones: () => h("p", { "data-test": "lent-clones" }, "c"), groups: () => h("p", { "data-test": "lent-groups" }, "g") });
  assert.equal(find("[data-test=board-tile-groups]")!.getAttribute("data-status"), "set");
  assert.equal(find("[data-test=board-tile-types]")!.getAttribute("data-status"), "bad");   // the one family the problem names
  assert.equal(find("[data-test=board-tile-states]")!.getAttribute("data-status"), "unchecked");   // the others are not read
  assert.match(find("[data-test=board-settings-presets] [data-test=board-pace-capacity]")!.textContent!, /2/);
  assert.ok(find("[data-test=board-settings-repositories] [data-test=lent-clones]"));
  assert.ok(find("[data-test=board-settings-groups] [data-test=lent-groups]"));
  assert.equal(findAll("[data-test=board-settings-reveal]").length, 0);
});

test("every section is folded by default, its body still in the page (hidden until found)", async () => {
  const { findAll } = await sections(RICH);
  const folds = findAll(".board-fold");
  assert.equal(folds.length, 17);
  assert.ok(folds.every((f) => f.getAttribute("data-open") === null && f.querySelector(".board-fold__body")!.getAttribute("hidden") === "until-found"));
});

test("« Tout déplier » opens every section, and then reads « Tout replier » and folds them", async () => {
  const { find, findAll } = await sections(RICH);
  const all = find("[data-test=board-settings-all]") as HTMLButtonElement;
  assert.match(all.textContent!, /Tout déplier/);
  all.click();
  await new Promise((r) => setTimeout(r, 0));
  assert.ok(findAll(".board-fold").every((f) => f.getAttribute("data-open") === "true"));
  assert.match(all.textContent!, /Tout replier/);
  all.click();
  await new Promise((r) => setTimeout(r, 0));
  assert.ok(findAll(".board-fold").every((f) => f.getAttribute("data-open") === null));
});

test("a section opened by hand makes the button say « Tout replier »", async () => {
  const { find } = await sections(RICH);
  (find("[data-test=board-settings-watch] .board-fold__head") as HTMLElement).click();
  await new Promise((r) => setTimeout(r, 0));
  assert.match(find("[data-test=board-settings-all]")!.textContent!, /Tout replier/);
});

test("the tiles are two grids, each under its intertitle: the file's families in the order of its grammar, then those read across", async () => {
  const { find, findAll } = await sections(RICH);
  assert.deepEqual(findAll("[data-test=board-grid-file] a").map((a) => a.getAttribute("data-test")!.replace("board-tile-", "")), ["board", "repositories", "recipes", "states", "columns", "types", "artifacts", "activity", "watch", "split", "targets", "routines", "presets", "test"]);
  assert.deepEqual(findAll("[data-test=board-grid-elsewhere] a").map((a) => a.getAttribute("data-test")!.replace("board-tile-", "")), ["posts", "groups", "lots"]);
  assert.match(find("[data-test=board-grid-file-title]")!.textContent!, /Le fichier.*dans l'ordre de sa grammaire/);
  assert.match(find("[data-test=board-grid-elsewhere-title]")!.textContent!, /Ailleurs.*lecture croisée/);
});

test("an unreadable board draws no workflow and no hint to click a state: the banner says why, the section only keeps what is known", async () => {
  const d = detail({ problem: "decisions : x", states: [] });
  const families = boardSettings(d, null, [], []);
  const { find } = await mount(Settings, { detail: d, families, places: null, linked: false, recruits: [], routines: [] }, { workflow: () => h("p", { "data-test": "lent-workflow" }, "w") });
  assert.equal(find("[data-test=lent-workflow]"), null);
  const ok = await mount(Settings, { detail: detail(), families: boardSettings(detail(), RICH, [], []), places: RICH, linked: true, recruits: [], routines: [] }, { workflow: () => h("p", { "data-test": "lent-workflow" }, "w") });
  assert.ok(ok.find("[data-test=board-settings-states] [data-test=lent-workflow]"));
});

test("a section never says « non déclaré » of what the file's check could not tell: it says « non vérifié », and the entries the view carries are shown", async () => {
  const d = detail({ problem: "", targets: [], tests: [{ id: "lint", argv: ["pnpm", "lint"], cwd: "", heavy: false, report: "" }] });
  const families = boardSettings(d, null, [], []);
  const { find } = await mount(Settings, { detail: d, families, places: null, linked: false, recruits: [], routines: [] });
  assert.ok(find("[data-test=board-test-lint]"), "the step the view carries is drawn");
  const targets = find("[data-test=board-settings-targets] [data-test=board-settings-none]")!.textContent!;
  assert.match(targets, /non vérifié : le fichier ne se lit pas/);
  assert.doesNotMatch(targets, /non déclaré/);
});
