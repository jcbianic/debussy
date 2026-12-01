import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { BoardView } from "../../utils/boards.ts";
import Table from "./Table.vue";

const board = (id: string, name: string, problem = ""): BoardView => ({
  id, name, description: "", routines: [], recipes: [], presets: [], preset: "", modified: false, watch: null, created_at: "", updated_at: "2026-11-08T10:00:00Z", requester: "director", requester_name: "director", start: "todo",
  states: problem ? [] : [{ id: "todo", label: "À faire", start: true, sources: null, when: "", end: "", fold: false, steward: null, demandable: [] }, { id: "done", label: "Fait", start: false, sources: ["todo"], when: "", end: "success", fold: false, steward: null, demandable: [] }],
  columns: [], types: [], issues: [], bounded: false, file: "", steward: { function: "board-steward", agent: "board-steward", agent_name: "board-steward" }, activity: { first: "awaits", late: 0 }, repositories: [{ id: "product", repository: "acme/p", role: "", default: true, product: true }], migration: "", former: [], problem, icon: "kanban", color: "", is_self: false, tests: [], targets: [], split_parent: "", group: "", group_rank: 0, capacity: 0, state_capacity: {}, state_pause: {}, paused: false, model: "", post: false,
});

test("a board's row shows its states in order, its name links to its configuration, and a click on the row selects it", async () => {
  const { findAll, emitted } = await mount(Table, { boards: [board("le flux", "Le flux"), board("self", "Soi")] });
  const [first, second] = findAll("[data-test=board-row]");
  assert.equal(first!.querySelector("a")!.getAttribute("href"), "/instance/boards/le%20flux");
  assert.match(first!.textContent!, /Le flux\s*À faire → Fait/);
  (second!.querySelector(".board-states") as HTMLElement).click();
  assert.deepEqual(emitted.select, [["self"]]);
});

test("a board's name carries its look: its icon on a tile of its colour", async () => {
  const { find } = await mount(Table, { boards: [{ ...board("self", "Soi"), icon: "rocket", color: "teal" }] });
  const mark = find("[data-test=board-row] .mark")!;
  assert.equal(mark.getAttribute("data-tint"), "teal");
  assert.equal(mark.querySelector("[data-icon]")!.getAttribute("data-icon"), "i-lucide-rocket");
});

test("a board whose definition no longer reads keeps its row, which says so and still leads to its configuration", async () => {
  const { findAll, emitted } = await mount(Table, { boards: [board("vieux", "Vieux", "decisions : se déclare dans un type de carte")] });
  const [row] = findAll("[data-test=board-row]");
  assert.equal(row!.querySelector("[data-test=board-unreadable]")!.textContent, "définition illisible");
  (row!.querySelector(".board-states") as HTMLElement).click();
  assert.deepEqual(emitted.select, [["vieux"]]);
});

test("only the instance's own board wears the « self » capsule, beside its name", async () => {
  const { findAll } = await mount(Table, { boards: [board("a", "A"), { ...board("self", "Soi"), is_self: true }] });
  const [a, self] = findAll("[data-test=board-row]");
  assert.equal(a!.querySelector("[data-test=board-self]"), null);
  assert.equal(self!.querySelector("[data-test=board-self]")!.textContent, "self");
});

test("each row has a delete action that asks for that board's deletion and does not select the row", async () => {
  const { findAll, emitted } = await mount(Table, { boards: [board("a", "A"), board("b", "B")] });
  const [, second] = findAll("[data-test=board-row]");
  const button = second!.querySelector("[data-test=board-remove-open]") as HTMLButtonElement;
  assert.equal(button.getAttribute("aria-label"), "Supprimer le board B");
  button.click();
  assert.deepEqual(emitted.remove, [["b"]]);
  assert.equal(emitted.select, undefined);
});

test("the id is not in the text of a row", async () => {
  const { find } = await mount(Table, { boards: [board("k7m2qx", "Atelier")] });
  assert.doesNotMatch(find("[data-test=board-row]")!.textContent ?? "", /k7m2qx/);
});

test("each row has a button that copies its id, exactly, and a click on it does not select the row", async () => {
  const { findAll, emitted } = await mount(Table, { boards: [board("k7m2qx", "Atelier"), board("b3xk9d", "Atelier")] });   // two boards may bear the same name
  const buttons = findAll("[data-test=board-row] [data-test=copy-id]") as HTMLButtonElement[];
  buttons[1]!.click();
  assert.deepEqual(emitted.copy, [["b3xk9d"]]);
  assert.equal(emitted.select, undefined);
});
