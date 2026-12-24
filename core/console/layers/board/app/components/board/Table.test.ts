import { nextTick } from "vue";
import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { tongueOf } from "../../../../../test/i18n.ts";
import { type ListedBoard, boardStatesSaid, boardsCounted } from "../../utils/boards.ts";
import Table from "./Table.vue";

const board = (id: string, name: string, problem = "", hidden = false): ListedBoard => ({
  id, name, description: "", routines: [], recipes: [], presets: [], preset: "", modified: false, watch: null, created_at: "", updated_at: "2026-11-08T10:00:00Z", requester: "director", requester_name: "director", start: "todo",
  states: problem ? [] : [{ id: "todo", label: "À faire", start: true, sources: null, when: "", end: "", fold: false, steward: null, demandable: [] }, { id: "done", label: "Fait", start: false, sources: ["todo"], when: "", end: "success", fold: false, steward: null, demandable: [] }],
  columns: [], artifacts_first: [], types: [], issues: [], pulls: [], lots: [], lots_meaning: "", bounded: false, project: "", statuses: {}, file: "", steward: { function: "board-steward", agent: "board-steward", agent_name: "board-steward", tunable: false }, activity: { first: "awaits", late: 0 }, repositories: [{ id: "product", repository: "acme/p", role: "", default: true, product: true }], problem, icon: "kanban", color: "", is_self: false, tests: [], targets: [], split_parent: "", group: "", group_rank: 0, capacity: 0, state_capacity: {}, state_pause: {}, paused: false, model: "", post: false, hidden,
});

test("a board's row shows its states in order, its name links to its configuration, and a click on the row selects it", async () => {
  const { findAll, emitted } = await mount(Table, { boards: [board("le flux", "Le flux"), board("self", "Soi")] });
  const [first, second] = findAll("[data-test=board-row]");
  assert.equal(first!.querySelector("a")!.getAttribute("href"), "/instance/boards/le%20flux");
  assert.match(first!.textContent!, /Le flux\s*2 états, de À faire à Fait/);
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

test("each row copies its id from its « ⋯ » menu, exactly, without showing it, and a click there does not select the row", async () => {
  const { find, findAll, emitted } = await mount(Table, { boards: [board("k7m2qx", "Atelier"), board("b3xk9d", "Atelier")] });
  assert.equal(find("[data-test=copy-id]"), null);
  (findAll("[data-test=board-row] [data-test=board-more]")[1] as HTMLButtonElement).click();
  await nextTick();
  assert.deepEqual([...findAll("[data-test=board-more-menu] [role=menuitem]")].map((i) => i.textContent!.trim()), ["Copier l'id"]);
  (find("[data-test=board-copy-id]") as HTMLButtonElement).click();
  await nextTick();
  assert.deepEqual(emitted.copy, [["b3xk9d"]]);
  assert.equal(emitted.select, undefined);
  assert.doesNotMatch(find("[data-test=boards]")!.textContent ?? "", /k7m2qx|b3xk9d/);
  assert.equal(find("[title*='b3xk9d']"), null);
});

test("the column « Dans ma barre » (« Pour vous seul ») is not the pause: a paused, shown row wears the amber capsule and « Affiché » pressed, and a hidden row is not dimmed", async () => {
  const { find, findAll } = await mount(Table, { boards: [{ ...board("a", "A"), paused: true }, board("b", "B", "", true)] });
  const head = find("[data-test=boards]")!.textContent!;
  assert.match(head, /Dans ma barre/);
  assert.match(head, /Pour vous seul/);
  const [a, b] = findAll("[data-test=board-row]");
  const pill = a!.querySelector("[data-test=board-paused]")!;
  assert.equal(pill.textContent, "en pause");
  assert.equal(pill.getAttribute("title"), "Arrêté pour tous : aucune carte n'avance");
  const pressed = (row: Element) => [...row.querySelectorAll(".segmented button[aria-pressed=true]")].map((x) => x.textContent!.trim());
  assert.deepEqual(pressed(a!), ["Affiché"]);
  assert.deepEqual(pressed(b!), ["Masqué"]);
  assert.equal(b!.querySelector("[data-test=board-paused]"), null);
  assert.doesNotMatch(b!.className, /dim|muted|paused|hidden/);
});

test("« Masqué » emits the board's id to be left out of the bar, « Affiché » to be put back, each with its tooltip, and the click does not select the row", async () => {
  const { findAll, emitted } = await mount(Table, { boards: [board("a", "A"), board("b", "B", "", true)] });
  const [a, b] = findAll("[data-test=board-row]");
  const button = (row: Element, label: string) => [...row.querySelectorAll(".segmented button")].find((x) => x.textContent!.trim() === label) as HTMLButtonElement;
  assert.equal(button(a!, "Masqué").getAttribute("title"), "Masquer A de ma barre : il continue de tourner");
  assert.equal(button(b!, "Affiché").getAttribute("title"), "Afficher B dans ma barre");
  button(a!, "Masqué").click();
  button(b!, "Affiché").click();
  assert.deepEqual(emitted.bar, [["a", false], ["b", true]]);
  assert.equal(emitted.select, undefined);
});

test("UX 90: the course is a short phrase, its chain in the tip, and « ⋯ » stands beside the name", async () => {
  const { find } = await mount(Table, { boards: [board("a", "A")] });
  const cell = find("[data-test=board-states]")!;
  assert.equal(cell.textContent, "2 états, de À faire à Fait");
  assert.equal(cell.getAttribute("title"), "À faire → Fait");
  assert.ok(find("[data-test=board-row] .board-name [data-test=board-more]"));
  assert.equal(find(".board-actions [data-test=board-more]"), null);
  assert.equal(boardStatesSaid({ states: [{ label: "Fait" }] }, tongueOf("fr")), "Fait");
});

test("UX 90: the page asks a board's name, never an id, and counts the boards apart from the posts'", () => {
  const fr = tongueOf("fr"), en = tongueOf("en");
  assert.equal(fr.t("board.list.searchPlaceholder"), "Nom du board");
  assert.equal(en.t("board.list.searchPlaceholder"), "Board name");
  assert.deepEqual([boardsCounted(1, 0, fr), boardsCounted(4, 1, fr), boardsCounted(0, 2, fr)], ["1 board", "4 boards · 1 de poste", "0 board · 2 de poste"]);
  assert.equal(boardsCounted(2, 1, en), "2 boards · 1 of a post");
});
