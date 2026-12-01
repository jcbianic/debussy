import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import SettingsStates from "./SettingsStates.vue";

const post = (agent: string) => ({ function: "stage-steward", agent, agent_name: agent.toUpperCase() });
const state = (id: string, more = {}) => ({ id, label: id.toUpperCase(), sources: null, when: "", demandable: [], end: "", fold: false, start: false, steward: null, ...more });
const board = (more = {}) => ({
  id: "b", states: [
    state("idea", { label: "Idée", start: true }),
    state("build", { label: "Chantier", sources: ["idea", "review"], demandable: ["spec"], steward: post("builder") }),
    state("review", { label: "Revue", sources: ["build"], when: "artifact = pr" }),
    state("done", { label: "Livrée", sources: ["review"], end: "success", fold: true }),
  ], state_capacity: {}, state_pause: {}, ...more,
});
const PLACES = { "states[0]": 4, "states[1]": 8 };
const text = (el: Element) => el.textContent!.replace(/\s+/g, " ").trim();
const mounted = (props = {}) => mount(SettingsStates, { board: board(), places: PLACES, linked: true, ...props });
const row = (find: (s: string) => Element | null, id: string) => find(`[data-test=board-state-${id}]`)!;
const cell = (r: Element, key: string) => text(r.querySelector(`[data-key='states.${key}']`)!);

test("one row per state, in the order of the file", async () => {
  const { findAll } = await mounted();
  assert.deepEqual(findAll("tr[data-test^=board-state-]").map((r) => r.getAttribute("data-test")), ["board-state-idea", "board-state-build", "board-state-review", "board-state-done"]);
});

test("a state with no `from` is entered from anywhere; one with sources names them by label", async () => {
  const { find } = await mounted();
  assert.match(cell(row(find, "idea"), "from"), /de partout/);
  assert.equal(cell(row(find, "build"), "from"), "Idée, Revue");
});

test("the start is marked, the end says its outcome, the fold is said: in the column of the cards", async () => {
  const { find } = await mounted();
  assert.ok(row(find, "idea").hasAttribute("data-start"));
  assert.ok(!row(find, "build").hasAttribute("data-start"));
  assert.match(text(row(find, "idea").querySelector("[data-key='states.start']")!), /départ/);
  assert.match(cell(row(find, "done"), "end"), /fin : réussie/);
  assert.match(cell(row(find, "done"), "fold"), /repliées/);
  assert.equal(row(find, "build").querySelector("[data-key='states.fold']"), null);
});

test("the entry condition and the demandable artifacts are the view's, in one column; the Stage Steward is a link to its page", async () => {
  const { find } = await mounted();
  assert.match(cell(row(find, "review"), "when"), /artifact = pr/);
  assert.match(cell(row(find, "build"), "demandable"), /demandable : spec/);
  assert.equal(row(find, "build").querySelector("[data-key='states.steward'] a")!.getAttribute("href"), "/agents/builder");
  assert.equal(row(find, "build").querySelector("[data-key='states.when']"), null, "a state with no condition has no condition");
});

test("six columns: the state, where from, the entry, the steward, the cards, the line; no capacity and no pause, which are this machine's, set on the board's page", async () => {
  const { find, findAll } = await mounted();
  assert.deepEqual(findAll("thead th").map((th) => th.textContent), ["État", "Depuis", "Entrée", "Stage Steward", "Cartes", "Ligne"]);
  assert.equal(find("[data-test=board-state-capacity]"), null);
  assert.equal(find("[data-test=board-state-pause]"), null);
});

test("the first cell holds the label, the id and the start in one block, never spread over the grid of a stacked row", async () => {
  const { find } = await mounted();
  const cells = [...row(find, "idea").querySelectorAll("td")];
  assert.equal(cells.length, 6);
  assert.ok(cells.every((td) => td.children.length === 1 && td.children[0]!.tagName === "DIV"), "each cell is one block");
  assert.match(text(cells[0]!), /Idée.*idea.*départ/);
});

test("the line of a state is a short chip « L4 » that reveals it while the editor shows this file; one the file does not declare says nothing", async () => {
  const { find, set, emitted } = await mounted();
  const chip = row(find, "idea").querySelector("[data-test=board-setting-reveal]") as HTMLElement;
  assert.equal(text(chip), "L4");
  chip.click();
  assert.deepEqual(emitted.reveal, [[4]]);
  assert.equal(row(find, "review").querySelector("[data-test=board-setting-reveal]"), null);
  await set({ linked: false });
  assert.equal(row(find, "idea").querySelector("[data-test=board-setting-reveal]"), null);
  assert.match(text(row(find, "idea")), /L4/);
});

test("each cell carries its column's label, for the stacked rows of a narrow screen", async () => {
  const { find } = await mounted();
  assert.equal(row(find, "idea").querySelector("[data-key='states.from']")!.closest("td")!.getAttribute("data-l"), "Depuis");
});
