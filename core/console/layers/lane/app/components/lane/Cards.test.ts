import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Cards from "./Cards.vue";

const quiet = { word: "manual", since: "", late: false, stalled: false, orchestrator: "", orchestrator_name: "", active: 0, cost_usd: 0, deposited: [], progress: "", progress_at: "", turn: 0, paused: false, paused_since: "", paused_reason: "" };
const placed = (id: number) => ({ card: { id, title: `Carte ${id}`, state: "todo", state_at: "", board: "flux", brief: "", requester: "director", requester_name: "director", created_at: "", updated_at: "", archived_at: null, type: "", issue: "", issue_url: "", routine: "" }, activity: quiet, moves: [], awaited: [], waiting: [], outcome: "" });
const col = (cards: ReturnType<typeof placed>[]) => ({ id: "a", label: "A", count: cards.length, states: [{ state: "todo", label: "À faire", start: true, fold: false, cards }] });
const props = (more = {}) => ({ columns: [col([placed(1)])], strays: [], busy: false, now: 0, folded: {}, cardTo: (c: { id: number }) => `/c/${c.id}`, sessionTo: (id: string) => `/s/${id}`, ...more });

test("the cards of the lane are drawn in the columns of its board, each leading to its page", async () => {
  const { find, findAll } = await mount(Cards, props({ columns: [col([placed(1), placed(2)])] }));
  assert.equal(findAll("[data-test=board-card]").length, 2);
  assert.equal(find("[data-test=board-card] a")!.getAttribute("href"), "/c/1");
});

test("a lane with no card says so, and the board's columns are not drawn", async () => {
  const { find } = await mount(Cards, props({ columns: [col([])] }));
  assert.ok(find("[data-test=lane-cards-empty]"));
  assert.equal(find("[data-test=board-columns]"), null);
});

test("dropping a card on another state moves nothing (its orchestrator moves it), and folding a tile is passed on", async () => {
  const card = { ...placed(1), moves: [{ state: "doing", label: "En cours", refused: "" }] };
  const columns = [{ id: "a", label: "A", count: 1, states: [
    { state: "todo", label: "À faire", start: true, fold: false, cards: [card] },
    { state: "doing", label: "En cours", start: false, fold: false, cards: [] },
  ] }];
  const { find, emitted } = await mount(Cards, props({ columns }));
  const fire = (el: Element, type: string) => el.dispatchEvent(new Event(type, { cancelable: true }));
  fire(find("[data-test=board-card]")!, "dragstart");
  fire(find("[data-test=board-state-doing]")!, "drop");
  assert.equal(emitted.move, undefined);
  (find("[aria-label^='Replier']") as HTMLElement).click();
  assert.deepEqual(emitted.fold, [[1, true]]);
});
