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

test("the start is marked, the end says its outcome, the fold is said", async () => {
  const { find } = await mounted();
  assert.ok(row(find, "idea").hasAttribute("data-start"));
  assert.ok(!row(find, "build").hasAttribute("data-start"));
  assert.match(cell(row(find, "done"), "end"), /réussie/);
  assert.match(cell(row(find, "done"), "fold"), /oui/);
  assert.match(cell(row(find, "build"), "fold"), /non/);
});

test("the entry condition and the demandable artifacts are the view's, the Stage Steward is a link to its page", async () => {
  const { find } = await mounted();
  assert.match(cell(row(find, "review"), "when"), /artifact = pr/);
  assert.match(cell(row(find, "build"), "demandable"), /spec/);
  assert.equal(row(find, "build").querySelector("[data-key='states.steward'] a")!.getAttribute("href"), "/agents/builder");
});

test("the capacity and the pause are those of this machine: read in state_capacity and state_pause, led to the board's page", async () => {
  const { find } = await mounted({ board: board({ state_capacity: { build: 2 }, state_pause: { review: "2026-11-30T10:00:00Z" } }) });
  assert.match(text(row(find, "build").querySelector("[data-test=board-state-capacity]")!), /2/);
  assert.match(text(row(find, "idea").querySelector("[data-test=board-state-capacity]")!), /sans limite/);
  assert.match(text(row(find, "review").querySelector("[data-test=board-state-pause]")!), /en pause/);
  assert.match(text(row(find, "build").querySelector("[data-test=board-state-pause]")!), /non/);
  assert.equal(row(find, "build").querySelector("[data-test=board-state-capacity] a")!.getAttribute("href"), "/boards/b");
});

test("the line of a state the file declares reveals it while the editor shows this file; one it does not declare says nothing", async () => {
  const { find, set, emitted } = await mounted();
  (row(find, "idea").querySelector("[data-test=board-setting-reveal]") as HTMLElement).click();
  assert.deepEqual(emitted.reveal, [[4]]);
  assert.equal(row(find, "review").querySelector("[data-test=board-setting-reveal]"), null);
  await set({ linked: false });
  assert.equal(row(find, "idea").querySelector("[data-test=board-setting-reveal]"), null);
  assert.match(text(row(find, "idea")), /ligne 4/);
});

test("each cell carries its column's label, for the stacked rows of a narrow screen", async () => {
  const { find } = await mounted();
  assert.equal(row(find, "idea").querySelector("[data-key='states.from']")!.getAttribute("data-l"), "Depuis");
});
