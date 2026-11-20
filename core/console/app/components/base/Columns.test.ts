import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import type { PlacedActivity, CardColumn, PlacedMove, PlacedCard } from "../../utils/tile.ts";
import { defineComponent, h } from "vue";
import Columns from "./Columns.vue";

const LABELS: Record<string, string> = { todo: "À faire", doing: "En cours", review: "En revue" };
/** A move to `state`, refused with `why` (empty: admitted), as the brick judged it. */
const move = (state: string, why = ""): PlacedMove => ({ state, label: LABELS[state] ?? state, refused: why });
const quiet: PlacedActivity = { word: "manual", since: "", late: false, stalled: false, orchestrator: "", orchestrator_name: "", active: 0, cost_usd: 0, deposited: [], progress: "", progress_at: "", turn: 0, paused: false, paused_since: "", paused_reason: "", waits_for: "", waits_on: "" };
const placed = (id: number, at: string, moves: PlacedMove[], awaited: PlacedCard["awaited"] = [], activity: Partial<PlacedActivity> = {}): PlacedCard => ({
  card: { id, title: `Carte ${id}`, state: at, state_at: "", board: "flux", brief: "", requester: "director", requester_name: "director", created_at: "", updated_at: "", archived_at: null, type: "", issue: "", issue_url: "", routine: "" },
  activity: { ...quiet, ...activity }, moves, awaited, waiting: [], outcome: "",
});
const COLUMNS: CardColumn[] = [
  { id: "todo", label: "À faire", count: 1, states: [
    { state: "todo", label: "À faire", start: true, fold: false, cards: [placed(1, "todo", [move("doing"), move("review", "pas depuis todo")])] },
  ] },
  { id: "work", label: "Travail", count: 1, states: [
    { state: "doing", label: "En cours", start: false, fold: false, cards: [placed(2, "doing", [move("todo"), move("review")])] },
    { state: "review", label: "En revue", start: false, fold: false, cards: [] },
  ] },
];
/** The page names the links: a card's page on its board, and a session's page by its id. */
const props = (more = {}) => ({
  columns: COLUMNS, strays: [], busy: false, cardTo: (c: PlacedCard["card"]) => `/boards/${c.board}/cards/${c.id}`, sessionTo: (id: string) => `/sessions/${id}`, ...more,
});
const text = (el: Element | null) => el?.textContent?.replace(/\s+/g, " ").trim();
const fire = (el: Element, type: string) => el.dispatchEvent(new Event(type, { cancelable: true }));

test("each column shows its count, and the heads of its states only when it has several or they are named apart", async () => {
  const { find } = await mount(Columns, props());
  assert.equal(text(find("[data-test=board-column-todo] header b")), "À faire");
  assert.equal(text(find("[data-test=board-column-work] header .num")), "1");
  assert.equal(find("[data-test=board-state-todo] .columns__state-head"), null);
  assert.equal(text(find("[data-test=board-state-doing] .columns__state-head")), "En cours");
  assert.equal(text(find("[data-test=board-state-review] .columns__state-empty")), "—");
});

test("a card links to the page the link names", async () => {
  const { findAll } = await mount(Columns, props({ cardTo: (c: PlacedCard["card"]) => `/else/${c.id}` }));
  const [, second] = findAll("[data-test=board-card]");
  assert.equal(second!.querySelector("a")!.getAttribute("href"), "/else/2");
});

test("a card is not dragged to another state: the Director moves none, its orchestrator does (ADR 0065)", async () => {
  const { find, findAll, emitted } = await mount(Columns, props());
  const [, second] = findAll("[data-test=board-card]");
  assert.equal(second!.getAttribute("draggable"), null);
  fire(second!, "dragstart");
  fire(find("[data-test=board-state-review]")!, "drop");
  assert.deepEqual(Object.keys(emitted), []);
});

test("cards at a state the board does not declare are set apart, with their state or none", async () => {
  const { find, set } = await mount(Columns, props());
  assert.equal(find("[data-test=board-strays]"), null);
  await set({ strays: [placed(3, "gone", [move("todo")]), placed(4, "", [move("todo")])] });
  const strays = [...find("[data-test=board-strays]")!.querySelectorAll("[data-test=board-card-state]")].map(text);
  assert.deepEqual(strays, ["gone", "sans état"]);
});

test("a card shows what it awaits, as its board names it, and nothing when it awaits nothing", async () => {
  const validation = { id: "validation", label: "Validation", on: ["demo"], options: [{ id: "ok", label: "Validé", green: true, note: false }] };
  const columns: CardColumn[] = [{ id: "review", label: "En revue", count: 2, states: [
    { state: "review", label: "En revue", start: true, fold: false, cards: [placed(1, "review", [], [validation], { word: "awaits" }), placed(2, "review", [])] },
  ] }];
  const { findAll } = await mount(Columns, props({ columns }));
  assert.deepEqual(findAll("[data-test=board-card-message]").map(text), ["attend : Validation"]);
});

test("each card is drawn as it is doing, and its relaunch is the page's to do", async () => {
  const failed = placed(2, "doing", [move("todo")], [], { word: "failed", orchestrator: "id-2", orchestrator_name: "card-2" });
  const columns: CardColumn[] = [{ ...COLUMNS[1]!, states: [{ ...COLUMNS[1]!.states[0]!, cards: [failed] }] }];
  const { find, emitted } = await mount(Columns, props({ columns }));
  assert.equal(find("[data-test=board-card]")!.getAttribute("data-activity"), "failed");
  assert.equal(find("[data-test=board-card-message] a")!.getAttribute("href"), "/sessions/id-2");   // its session's page is the page's to name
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
  assert.deepEqual(emitted.fold, [[1, true]]);
});

test("a state its board folds shows its cards folded by default, which the reader may still unfold one by one", async () => {
  const columns: CardColumn[] = [{ ...COLUMNS[1]!, states: [{ ...COLUMNS[1]!.states[0]!, fold: true }, COLUMNS[1]!.states[1]!] }];
  const lines = async (more = {}) => (await mount(Columns, props({ columns, ...more }))).findAll("[data-test=board-card]").map((c) => c.hasAttribute("data-folded"));
  assert.deepEqual(await lines(), [true]);
  assert.deepEqual(await lines({ folded: { 2: false } }), [false]);
  const { find, emitted } = await mount(Columns, props({ columns }));
  (find("[aria-expanded=false]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.fold, [[2, false]]);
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

test("the page draws what holds a state's cards back in the head of a column that has one state, in each state's head otherwise", async () => {
  const wrapper = defineComponent({ render: () => h(Columns, props(), { limit: (p: { state: string }) => h("i", { class: "slot-limit" }, p.state) }) });
  const { find, findAll } = await mount(wrapper);
  assert.deepEqual(findAll(".slot-limit").map((e) => e.textContent), ["todo", "doing", "review"]);
  assert.ok(find("[data-test=board-column-todo] header .slot-limit"));   // one state: in the column's head
  assert.equal(find("[data-test=board-column-work] header .slot-limit"), null);
  assert.ok(find("[data-test=board-state-doing] .columns__state-head .slot-limit"));   // several: in each state's head
});

test("the verdict a tile offers is the page's to open: the columns relay it with the card's number", async () => {
  const validation = { id: "validation", label: "Validation", on: ["demo"], options: [{ id: "ok", label: "Validé", green: true, note: false }] };
  const columns: CardColumn[] = [{ id: "review", label: "En revue", count: 1, states: [
    { state: "review", label: "En revue", start: true, fold: false, cards: [placed(7, "review", [], [validation], { word: "awaits" })] },
  ] }];
  const { find, emitted } = await mount(Columns, props({ columns }));
  (find("[data-test=board-decide]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.decide, [[7]]);
});
