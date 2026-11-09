import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { BoardColumn, BoardMove, BoardPlaced, BoardType } from "../../utils/boards.ts";
import Columns from "./Columns.vue";

const LABELS: Record<string, string> = { todo: "À faire", doing: "En cours", review: "En revue" };
/** A move to `state`, refused with `why` (empty: admitted), as the brick judged it. */
const move = (state: string, why = ""): BoardMove => ({ state, label: LABELS[state] ?? state, refused: why });
const placed = (id: number, at: string, moves: BoardMove[]): BoardPlaced => ({
  card: { id, title: `Carte ${id}`, state: at, board: "flux", type: "carte", brief: "", requester: "director", created_at: "", updated_at: "", archived_at: null },
  outcome: "", moves,
});
const COLUMNS: BoardColumn[] = [
  { id: "todo", label: "À faire", count: 1, lanes: [
    { state: "todo", label: "À faire", start: true, cards: [placed(1, "todo", [move("doing"), move("review", "pas depuis todo")])] },
  ] },
  { id: "work", label: "Travail", count: 1, lanes: [
    { state: "doing", label: "En cours", start: false, cards: [placed(2, "doing", [move("todo"), move("review")])] },
    { state: "review", label: "En revue", start: false, cards: [] },
  ] },
];
const TYPES: BoardType[] = [{ id: "carte", label: "Carte", description: "", states: ["todo", "doing", "review"], birth: "todo", sources: {}, success: ["review"], failure: [] }];
const props = (more = {}) => ({ columns: COLUMNS, strays: [], types: TYPES, busy: false, ...more });
const text = (el: Element | null) => el?.textContent?.replace(/\s+/g, " ").trim();
const fire = (el: Element, type: string) => el.dispatchEvent(new Event(type, { cancelable: true }));

test("each column shows its count, and its lanes only when it has several or they are named apart", async () => {
  const { find } = await mount(Columns, props());
  assert.equal(text(find("[data-test=board-column-todo] header b")), "À faire");
  assert.equal(text(find("[data-test=board-column-work] header .num")), "1");
  assert.equal(find("[data-test=board-lane-todo] .board-lane__head"), null);
  assert.equal(text(find("[data-test=board-lane-doing] .board-lane__head")), "En cours");
  assert.equal(text(find("[data-test=board-lane-review] .board-lane__empty")), "—");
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
  fire(find("[data-test=board-lane-doing]")!, "drop");
  assert.equal(emitted.move, undefined);
  fire(second!, "dragstart");
  fire(find("[data-test=board-lane-review]")!, "drop");
  assert.deepEqual(emitted.move, [[2, "review"]]);
  fire(first!, "dragstart");
  fire(find("[data-test=board-lane-review]")!, "drop");
  assert.deepEqual(emitted.move, [[2, "review"]]);
});

test("while a card is dragged, a lane its board refuses says why", async () => {
  const { find, findAll, set } = await mount(Columns, props());
  fire(findAll("[data-test=board-card]")[0]!, "dragstart");
  await set({});
  assert.equal(text(find("[data-test=board-lane-review] [data-test=board-lane-refused]")), "pas depuis todo");
  assert.equal(find("[data-test=board-lane-doing] [data-test=board-lane-refused]"), null);
});

test("while the board is busy, and for a card its board lets go nowhere, the menu is off", async () => {
  const menus = async (more = {}) => (await mount(Columns, props(more))).findAll("[data-test=board-move]").map((m) => (m as HTMLSelectElement).disabled);
  assert.deepEqual(await menus(), [false, false]);
  assert.deepEqual(await menus({ busy: true }), [true, true]);
  const stuck = placed(1, "todo", [move("doing", "non"), move("review", "non")]);
  assert.deepEqual(await menus({ columns: [{ ...COLUMNS[0]!, lanes: [{ ...COLUMNS[0]!.lanes[0]!, cards: [stuck] }] }] }), [true]);
});

test("cards at a state the board does not declare are set apart, with their state or none", async () => {
  const { find, set } = await mount(Columns, props());
  assert.equal(find("[data-test=board-strays]"), null);
  await set({ strays: [placed(3, "gone", [move("todo")]), placed(4, "", [move("todo")])] });
  const strays = [...find("[data-test=board-strays]")!.querySelectorAll(".board-card .num")].map(text);
  assert.deepEqual(strays, ["gone · Carte", "sans état · Carte"]);
});

test("each card says its type, and the cards off their path are apart with theirs", async () => {
  const { findAll, find } = await mount(Columns, props({ strays: [placed(3, "gone", [move("todo")])] }));
  assert.deepEqual(findAll("[data-test=board-card-type]").map((e) => e.textContent), ["Carte", "Carte"]);
  assert.match(text(find("[data-test=board-stray]"))!, /gone · Carte/);
});
