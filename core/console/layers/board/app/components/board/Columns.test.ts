import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { BoardColumn, BoardPlaced, BoardState, BoardView } from "../../utils/boards.ts";
import Columns from "./Columns.vue";

const state = (id: string, label: string): BoardState => ({ id, label, start: id === "todo", sources: null, when: "" });
const BOARD: BoardView = {
  id: "flux", name: "Flux", description: "", created_at: "", updated_at: "", requester: "director", start: "todo",
  states: [state("todo", "À faire"), state("doing", "En cours"), state("review", "En revue")],
  columns: [], artifacts: [], master: { model: "", instructions: "" },
};
const placed = (id: number, at: string, targets: string[]): BoardPlaced => ({
  card: { id, title: `Carte ${id}`, state: at, board: "flux", brief: "", requester: "director", created_at: "", updated_at: "" }, targets,
});
const COLUMNS: BoardColumn[] = [
  { id: "todo", label: "À faire", count: 1, lanes: [{ state: "todo", label: "À faire", start: true, cards: [placed(1, "todo", ["doing"])] }] },
  { id: "work", label: "Travail", count: 1, lanes: [
    { state: "doing", label: "En cours", start: false, cards: [placed(2, "doing", ["todo", "review"])] },
    { state: "review", label: "En revue", start: false, cards: [] },
  ] },
];
const props = (more = {}) => ({ board: BOARD, columns: COLUMNS, strays: [], busy: false, ...more });
const text = (el: Element | null) => el?.textContent?.replace(/\s+/g, " ").trim();

/** A drop of card `id`, dragged from `from`: what the browser hands the handler (happy-dom's DragEvent carries no data). */
function dropped(id: number, from: string) {
  const data = new DataTransfer();
  data.setData("text/plain", `${id}:${from}`);
  return Object.assign(new Event("drop", { cancelable: true }), { dataTransfer: data });
}

test("each column shows its count, and its lanes only when it has several or they are named apart", async () => {
  const { find } = await mount(Columns, props());
  assert.equal(text(find("[data-test=board-column-todo] header b")), "À faire");
  assert.equal(text(find("[data-test=board-column-work] header .num")), "1");
  assert.equal(find("[data-test=board-lane-todo] .board-lane__head"), null);
  assert.equal(text(find("[data-test=board-lane-doing] .board-lane__head")), "En cours");
  assert.equal(text(find("[data-test=board-lane-review] .board-lane__empty")), "—");
});

test("a card links to its page, and offers the states it may go to, by their labels", async () => {
  const { findAll } = await mount(Columns, props());
  const card = findAll("[data-test=board-card]")[1]!;
  assert.equal(card.querySelector("a")!.getAttribute("href"), "/cards/2");
  const options = [...card.querySelectorAll("option")].map((o) => [o.getAttribute("value"), o.textContent]);
  assert.deepEqual(options, [["", "déplacer vers…"], ["todo", "À faire"], ["review", "En revue"]]);
});

test("picking a state in a card's menu asks to move it there, and the menu returns to its prompt", async () => {
  const { findAll, emitted } = await mount(Columns, props());
  const menu = findAll("[data-test=board-move]")[1] as HTMLSelectElement;
  menu.value = "review";
  menu.dispatchEvent(new Event("change"));
  assert.deepEqual(emitted.move, [[2, "review"]]);
  assert.equal(menu.value, "");
});

test("dropping a card on another state asks to move it; on its own state, nothing", async () => {
  const { find, emitted } = await mount(Columns, props());
  find("[data-test=board-lane-doing]")!.dispatchEvent(dropped(2, "doing"));
  assert.equal(emitted.move, undefined);
  find("[data-test=board-lane-review]")!.dispatchEvent(dropped(2, "doing"));
  assert.deepEqual(emitted.move, [[2, "review"]]);
});

test("while the board is busy, and for a card with nowhere to go, the menu is off", async () => {
  const menus = async (more = {}) => (await mount(Columns, props(more))).findAll("[data-test=board-move]").map((m) => (m as HTMLSelectElement).disabled);
  assert.deepEqual(await menus(), [false, false]);
  assert.deepEqual(await menus({ busy: true }), [true, true]);
  assert.deepEqual(await menus({ columns: [{ ...COLUMNS[0]!, lanes: [{ ...COLUMNS[0]!.lanes[0]!, cards: [placed(1, "todo", [])] }] }] }), [true]);
});

test("cards at a state the board does not declare are set apart, with their state or none", async () => {
  const { find, set } = await mount(Columns, props());
  assert.equal(find("[data-test=board-strays]"), null);
  await set({ strays: [placed(3, "gone", ["todo"]), placed(4, "", ["todo"])] });
  const strays = [...find("[data-test=board-strays]")!.querySelectorAll(".board-card .num")].map(text);
  assert.deepEqual(strays, ["gone", "sans état"]);
});
