import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { BoardActivity, BoardColumn, BoardMove, BoardPlaced } from "../../utils/boards.ts";
import { defineComponent, h } from "vue";
import Columns from "./Columns.vue";

const LABELS: Record<string, string> = { todo: "À faire", doing: "En cours", review: "En revue" };
/** A move to `state`, refused with `why` (empty: admitted), as the brick judged it. */
const move = (state: string, why = ""): BoardMove => ({ state, label: LABELS[state] ?? state, refused: why });
const quiet: BoardActivity = { word: "manual", since: "", late: false, orchestrator: "", orchestrator_name: "", active: 0, cost_usd: 0, deposited: [], progress: "", progress_at: "" };
const placed = (id: number, at: string, moves: BoardMove[], awaited: BoardPlaced["awaited"] = [], activity: Partial<BoardActivity> = {}): BoardPlaced => ({
  card: { id, title: `Carte ${id}`, state: at, state_at: "", board: "flux", brief: "", requester: "director", requester_name: "director", created_at: "", updated_at: "", archived_at: null, type: "", issue: "", issue_url: "" },
  activity: { ...quiet, ...activity }, moves, awaited,
});
const COLUMNS: BoardColumn[] = [
  { id: "todo", label: "À faire", count: 1, states: [
    { state: "todo", label: "À faire", start: true, cards: [placed(1, "todo", [move("doing"), move("review", "pas depuis todo")])] },
  ] },
  { id: "work", label: "Travail", count: 1, states: [
    { state: "doing", label: "En cours", start: false, cards: [placed(2, "doing", [move("todo"), move("review")])] },
    { state: "review", label: "En revue", start: false, cards: [] },
  ] },
];
const props = (more = {}) => ({ columns: COLUMNS, strays: [], busy: false, ...more });
const text = (el: Element | null) => el?.textContent?.replace(/\s+/g, " ").trim();
const fire = (el: Element, type: string) => el.dispatchEvent(new Event(type, { cancelable: true }));

test("each column shows its count, and the heads of its states only when it has several or they are named apart", async () => {
  const { find } = await mount(Columns, props());
  assert.equal(text(find("[data-test=board-column-todo] header b")), "À faire");
  assert.equal(text(find("[data-test=board-column-work] header .num")), "1");
  assert.equal(find("[data-test=board-state-todo] .board-state__head"), null);
  assert.equal(text(find("[data-test=board-state-doing] .board-state__head")), "En cours");
  assert.equal(text(find("[data-test=board-state-review] .board-state__empty")), "—");
});

test("a card links to its page in its board, and offers every other state, a refused one off and marked, with its reason", async () => {
  const { findAll } = await mount(Columns, props());
  const [first, second] = findAll("[data-test=board-card]");
  assert.equal(second!.querySelector("a")!.getAttribute("href"), "/boards/flux/cards/2");
  const options = [...first!.querySelectorAll("option")].map((o) => [o.getAttribute("value"), o.textContent, o.disabled, o.getAttribute("title")]);
  assert.deepEqual(options, [
    ["", "déplacer vers…", false, null],
    ["doing", "En cours", false, null],
    ["review", "En revue (refusé)", true, "pas depuis todo"],
  ]);
});

test("picking a state in a card's menu asks to move it there, and the menu returns to its prompt", async () => {
  const { findAll, emitted } = await mount(Columns, props());
  const menu = findAll("[data-test=board-move]")[1] as HTMLSelectElement;
  menu.value = "review";
  menu.dispatchEvent(new Event("change"));
  assert.deepEqual(emitted.move, [[2, "review"]]);
  assert.equal(menu.value, "");
});

test("dropping a card on another state asks to move it; on its own state, or one its board refuses, nothing", async () => {
  const { find, findAll, emitted } = await mount(Columns, props());
  const [first, second] = findAll("[data-test=board-card]");
  fire(second!, "dragstart");
  fire(find("[data-test=board-state-doing]")!, "drop");
  assert.equal(emitted.move, undefined);
  fire(second!, "dragstart");
  fire(find("[data-test=board-state-review]")!, "drop");
  assert.deepEqual(emitted.move, [[2, "review"]]);
  fire(first!, "dragstart");
  fire(find("[data-test=board-state-review]")!, "drop");
  assert.deepEqual(emitted.move, [[2, "review"]]);
});

test("while a card is dragged, a state its board refuses says why", async () => {
  const { find, findAll, set } = await mount(Columns, props());
  fire(findAll("[data-test=board-card]")[0]!, "dragstart");
  await set({});
  assert.equal(text(find("[data-test=board-state-review] [data-test=board-state-refused]")), "pas depuis todo");
  assert.equal(find("[data-test=board-state-doing] [data-test=board-state-refused]"), null);
});

test("while the board is busy, and for a card its board lets go nowhere, the menu is off", async () => {
  const menus = async (more = {}) => (await mount(Columns, props(more))).findAll("[data-test=board-move]").map((m) => (m as HTMLSelectElement).disabled);
  assert.deepEqual(await menus(), [false, false]);
  assert.deepEqual(await menus({ busy: true }), [true, true]);
  const stuck = placed(1, "todo", [move("doing", "non"), move("review", "non")]);
  assert.deepEqual(await menus({ columns: [{ ...COLUMNS[0]!, states: [{ ...COLUMNS[0]!.states[0]!, cards: [stuck] }] }] }), [true]);
});

test("cards at a state the board does not declare are set apart, with their state or none", async () => {
  const { find, set } = await mount(Columns, props());
  assert.equal(find("[data-test=board-strays]"), null);
  await set({ strays: [placed(3, "gone", [move("todo")]), placed(4, "", [move("todo")])] });
  const strays = [...find("[data-test=board-strays]")!.querySelectorAll("[data-test=board-card-state]")].map(text);
  assert.deepEqual(strays, ["gone", "sans état"]);
});

test("a card shows what it awaits, as its board names it, and nothing when it awaits nothing", async () => {
  const validation = { id: "validation", label: "Validation", on: ["demo"], by: "director", options: [{ id: "ok", label: "Validé", green: true, note: false }] };
  const columns: BoardColumn[] = [{ id: "review", label: "En revue", count: 2, states: [
    { state: "review", label: "En revue", start: true, cards: [placed(1, "review", [], [validation], { word: "awaits" }), placed(2, "review", [])] },
  ] }];
  const { findAll } = await mount(Columns, props({ columns }));
  assert.deepEqual(findAll("[data-test=board-card-message]").map(text), ["attend : Validation"]);
});

test("each card is drawn as it is doing, and its relaunch is the page's to do", async () => {
  const failed = placed(2, "doing", [move("todo")], [], { word: "failed", orchestrator: "id-2", orchestrator_name: "card-2" });
  const columns: BoardColumn[] = [{ ...COLUMNS[1]!, states: [{ ...COLUMNS[1]!.states[0]!, cards: [failed] }] }];
  const { find, emitted } = await mount(Columns, props({ columns }));
  assert.equal(find("[data-test=board-card]")!.getAttribute("data-activity"), "failed");
  (find("[data-test=board-relaunch]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.relaunch, [[2]]);
});

test("the cards are folded to a line when the page says so, all at once or one by one, and a fold is the page's to keep", async () => {
  const lines = async (more = {}) => (await mount(Columns, props(more))).findAll("[data-test=board-card]").map((c) => c.hasAttribute("data-folded"));
  assert.deepEqual(await lines(), [false, false]);
  assert.deepEqual(await lines({ dense: true }), [true, true]);
  assert.deepEqual(await lines({ dense: true, folded: { 2: false } }), [true, false]);
  assert.deepEqual(await lines({ folded: { 1: true } }), [true, false]);
  const { find, emitted } = await mount(Columns, props());
  (find("[aria-expanded=true]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.fold, [[1]]);
});

test("the way to create a card is offered at the start state only", async () => {
  const wrapper = defineComponent({ render: () => h(Columns, props(), { start: () => h("button", { "data-test": "new" }, "Nouvelle carte") }) });
  const { findAll, find } = await mount(wrapper);
  assert.equal(findAll("[data-test=new]").length, 1);
  assert.ok(find("[data-test=board-state-todo] [data-test=new]"));
});

test("it follows the start mark onto another column", async () => {
  const moved = COLUMNS.map((c) => ({ ...c, states: c.states.map((s) => ({ ...s, start: s.state === "review" })) }));
  const wrapper = defineComponent({ render: () => h(Columns, props({ columns: moved }), { start: () => h("button", { "data-test": "new" }) }) });
  const { find } = await mount(wrapper);
  assert.ok(find("[data-test=board-column-work] [data-test=board-state-review] [data-test=new]"));
  assert.equal(find("[data-test=board-state-todo] [data-test=new]"), null);
});
