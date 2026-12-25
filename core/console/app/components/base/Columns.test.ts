import { test, type TestContext } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import { keepSame } from "../../utils/polling.ts";
import type { PlacedActivity, CardColumn, PlacedCard } from "../../utils/tile.ts";
import { defineComponent, h, nextTick, ref } from "vue";
import type { CardSplit, SplitGroup } from "../../utils/split.ts";
import Columns from "./Columns.vue";
import ColumnsFixture from "../../../test/fixtures/ColumnsFixture.vue";
import { columnOrder } from "../../utils/columnOrder.ts";

const quiet: PlacedActivity = { word: "manual", since: "", late: false, late_by: null, stalled: false, handler: "", handler_name: "", handler_agent: "", active: 0, at_work: [], participants: [], cost_usd: 0, deposited: [], progress: "", progress_at: "", turn: 0, paused: false, paused_since: "", paused_reason: "", waits_for: "", waits_on: [], waits_at: "", kept_by: "", failure: "", quota_cut_at: "", missed: [], jobs: [] };
const placed = (id: number, at: string, awaited: PlacedCard["awaited"] = [], activity: Partial<PlacedActivity> = {}): PlacedCard => ({
  held: [],
  card: { tuning: null, pull: "", pull_url: "", id, title: `Carte ${id}`, state: at, state_at: "", board: "flux", board_name: "Flux", learns: "", theme: "", lot: "", learns_name: "", asked_from: "", asked_from_name: "", requester: "director", director_name: "", state_label: "", type_label: "", director: "", requester_name: "director", created_at: "", updated_at: "", archived_at: null, type: "", issue: "", issue_url: "", routine: "", picked_by: 0, parent: 0 },
  activity: { ...quiet, ...activity }, awaited, waiting: [], answered: [], outcome: "", out: [], follows: [], blockers: [], unblocks: [], arrived: 0, title_provisional: false, for_reader: true,
});
const COLUMNS: CardColumn[] = [
  { id: "todo", label: "À faire", count: 1, groups: [], drain: true, states: [
    { state: "todo", label: "À faire", start: true, fold: false, grouped: 0, end: "", total: 0, lots: {}, cards: [placed(1, "todo")] },
  ] },
  { id: "work", label: "Travail", count: 1, groups: [], drain: false, states: [
    { state: "doing", label: "En cours", start: false, fold: false, grouped: 0, end: "", total: 0, lots: {}, cards: [placed(2, "doing")] },
    { state: "review", label: "En revue", start: false, fold: false, grouped: 0, end: "", total: 0, lots: {}, cards: [] },
  ] },
];
const props = (more = {}) => ({
  columns: COLUMNS, strays: [], busy: false, cardTo: (c: { id: number }) => `/boards/flux/cards/${c.id}`, sessionTo: (id: string) => `/sessions/${id}`, ...more,
});
const text = (el: Element | null) => el?.textContent?.replace(/\s+/g, " ").trim();
const fire = (el: Element, type: string) => el.dispatchEvent(new Event(type, { cancelable: true }));

const F = (dense: boolean, cards: Record<number, boolean> = {}) => ({ dense, splits: {}, cards });

test("each column shows its count, and the heads of its states only when it has several or they are named apart", async () => {
  const { find } = await mount(Columns, props());
  assert.equal(text(find("[data-test=board-column-todo] header b")), "À faire");
  assert.equal(text(find("[data-test=board-column-work] header .num")), "1");
  assert.equal(find("[data-test=board-state-todo] .columns__state-head"), null);
  assert.equal(text(find("[data-test=board-state-doing] .columns__state-head")), "En cours");
  assert.equal(text(find("[data-test=board-state-review] .columns__state-empty")), "—");
});

test("a card links to the page the link names", async () => {
  const { findAll } = await mount(Columns, props({ cardTo: (c: { id: number }) => `/else/${c.id}` }));
  const [, second] = findAll("[data-test=board-card]");
  assert.equal(second!.querySelector("a")!.getAttribute("href"), "/else/2");
});

test("a card is not dragged to another state: the Director moves none, its handler does (ADR 0065)", async () => {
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
  await set({ strays: [placed(3, "gone"), placed(4, "")] });
  const strays = [...find("[data-test=board-strays]")!.querySelectorAll("[data-test=board-card-state]")].map(text);
  assert.deepEqual(strays, ["gone", "sans état"]);
});

test("a card shows what it awaits, as its board names it, and nothing when it awaits nothing", async () => {
  const validation = { id: "validation", label: "Validation", on: ["demo"], options: [{ id: "ok", label: "Validé", green: true, note: false, closes: false }] };
  const columns: CardColumn[] = [{ id: "review", label: "En revue", count: 2, groups: [], drain: false, states: [
    { state: "review", label: "En revue", start: true, fold: false, grouped: 0, end: "", total: 0, lots: {}, cards: [placed(1, "review", [validation], { word: "awaits" }), placed(2, "review")] },
  ] }];
  const { findAll } = await mount(Columns, props({ columns }));
  assert.deepEqual(findAll("[data-test=board-card-message]").map(text), ["attend : Validation"]);
});

test("a card out of range is marked on its tile in its column, and the one in range is not", async () => {
  const columns: CardColumn[] = [{ id: "review", label: "En revue", count: 2, groups: [], drain: false, states: [
    { state: "review", label: "En revue", start: true, fold: false, grouped: 0, end: "", total: 0, lots: {}, cards: [{ ...placed(1, "review"), out: ["cost"] }, placed(2, "review")] },
  ] }];
  const { findAll } = await mount(Columns, props({ columns }));
  assert.deepEqual(findAll("[data-out]").map((x) => x.getAttribute("aria-label")), ["Coût hors plage"]);
});

test("each card is drawn as it is doing, and its relaunch is the page's to do", async () => {
  const failed = placed(2, "doing", [], { word: "failed", handler: "id-2", handler_name: "card-2" });
  const columns: CardColumn[] = [{ ...COLUMNS[1]!, states: [{ ...COLUMNS[1]!.states[0]!, cards: [failed] }] }];
  const { find, emitted } = await mount(Columns, props({ columns }));
  assert.equal(find("[data-test=board-card]")!.getAttribute("data-activity"), "failed");
  assert.equal(find("[data-test=board-card-message] a")!.getAttribute("href"), "/sessions/id-2");
  (find("[data-test=board-relaunch]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.relaunch, [[2]]);
});

test("the cards are folded to a line when the page says so, all at once or one by one, and a fold is the page's to keep", async () => {
  const lines = async (more = {}) => (await mount(Columns, props(more))).findAll("[data-test=board-card]").map((c) => c.hasAttribute("data-folded"));
  assert.deepEqual(await lines(), [false, false]);
  assert.deepEqual(await lines({ folds: F(true) }), [true, true]);
  assert.deepEqual(await lines({ folds: F(true, { 2: false }) }), [true, false]);
  assert.deepEqual(await lines({ folds: F(false, { 1: true }) }), [true, false]);
  const { find, emitted } = await mount(Columns, props());
  (find("[aria-expanded=true]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.fold, [[1, true]]);
});

test("a state its board folds shows its cards folded by default, which the reader may still unfold one by one", async () => {
  const columns: CardColumn[] = [{ ...COLUMNS[1]!, states: [{ ...COLUMNS[1]!.states[0]!, fold: true }, COLUMNS[1]!.states[1]!] }];
  const lines = async (more = {}) => (await mount(Columns, props({ columns, ...more }))).findAll("[data-test=board-card]").map((c) => c.hasAttribute("data-folded"));
  assert.deepEqual(await lines(), [true]);
  assert.deepEqual(await lines({ folds: F(false, { 2: false }) }), [false]);
  const { find, emitted } = await mount(Columns, props({ columns }));
  (find("[aria-expanded=false]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.fold, [[2, false]]);
});

test("the way to create a card is offered at the start state only", async () => {
  const wrapper = defineComponent({ render: () => h(Columns, props(), { start: () => h("button", { "data-test": "new" }, "Nouvelle carte") }) });
  const { findAll, find } = await mount(wrapper);
  assert.equal(findAll("[data-test=new]").length, 1);
  assert.ok(find("[data-test=board-column-todo] > [data-test=new]"));
});

test("the start slot leads the birth column, before the halo of a group", async () => {
  const columns = withGroups({ todo: [{ parent: 40, here: 1, cards: [inState(40, "todo")] }] }, { todo: [placed(1, "todo")] });
  const wrapper = defineComponent({ render: () => h(Columns, props({ columns, splits: [SPLIT40] }), { start: () => h("button", { "data-test": "new" }, "Nouvelle carte") }) });
  const { find, findAll } = await mount(wrapper);
  const col = find("[data-test=board-column-todo]")!;
  const kids = [...col.children];
  const at = (sel: string) => kids.findIndex((k) => k.matches(sel) || k.querySelector(sel) !== null);
  assert.equal(findAll("[data-test=new]").length, 1);
  assert.ok(at("[data-test=new]") >= 0 && at("[data-test=new]") < at("[data-test=split-group]"));
  assert.equal(find("[data-test=board-state-todo] [data-test=new]"), null);
});

test("it follows the start mark onto another column", async () => {
  const moved = COLUMNS.map((c) => ({ ...c, states: c.states.map((s) => ({ ...s, start: s.state === "review" })) }));
  const wrapper = defineComponent({ render: () => h(Columns, props({ columns: moved }), { start: () => h("button", { "data-test": "new" }) }) });
  const { find } = await mount(wrapper);
  assert.ok(find("[data-test=board-column-work] > [data-test=new]"));
  assert.equal(find("[data-test=board-column-todo] [data-test=new]"), null);
});

test("the page draws what holds a state's cards back in the head of a column that has one state, in each state's head otherwise", async () => {
  const wrapper = defineComponent({ render: () => h(Columns, props(), { limit: (p: { state: string }) => h("i", { class: "slot-limit" }, p.state) }) });
  const { find, findAll } = await mount(wrapper);
  assert.deepEqual(findAll(".slot-limit").map((e) => e.textContent), ["todo", "doing", "review"]);
  assert.ok(find("[data-test=board-column-todo] header .slot-limit"));
  assert.equal(find("[data-test=board-column-work] header .slot-limit"), null);
  assert.ok(find("[data-test=board-state-doing] .columns__state-head .slot-limit"));
});

test("the verdict a tile offers is the page's to open: the columns relay it with the card's number", async () => {
  const validation = { id: "validation", label: "Validation", on: ["demo"], options: [{ id: "ok", label: "Validé", green: true, note: false, closes: false }] };
  const columns: CardColumn[] = [{ id: "review", label: "En revue", count: 1, groups: [], drain: false, states: [
    { state: "review", label: "En revue", start: true, fold: false, grouped: 0, end: "", total: 0, lots: {}, cards: [placed(7, "review", [validation], { word: "awaits" })] },
  ] }];
  const { find, emitted } = await mount(Columns, props({ columns }));
  (find("[data-test=board-decide]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.decide, [[7]]);
});

test("a card's keeper is told by its tile, and the page is told by the columns", async () => {
  const kept = placed(2, "doing", [], { word: "idle", stalled: true, kept_by: "task-flux-1", handler: "id-2", handler_name: "card-2" });
  const columns: CardColumn[] = [{ ...COLUMNS[1]!, states: [{ ...COLUMNS[1]!.states[0]!, cards: [kept] }] }];
  const { find, emitted } = await mount(Columns, props({ columns }));
  (find("[data-test=board-card-keeper]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.keeper, [[2, "task-flux-1"]]);
});

const SPLIT = (parent: number, columns: string[]): CardSplit => ({ parent, title: `Mère ${parent}`, cards: [], done: 0, total: 2, waiting: 1, columns });

test("a board with no split draws no band", async () => {
  const { find } = await mount(Columns, props());
  assert.equal(find("[data-test=split-band]"), null);
});

test("a split is a band above the columns, from its first to its last, its title linked by the page's route", async () => {
  const { find, findAll } = await mount(Columns, props({ board: "flux", splits: [SPLIT(40, ["todo", "work"])] }));
  const band = find("[data-test=split-band]") as HTMLElement;
  assert.equal(text(band.querySelector("[data-test=split-tag]")), "Carte mère 40");
  assert.equal(band.querySelector("[data-test=split-title]")!.getAttribute("href"), "/boards/flux/cards/40");
  assert.equal(band.style.getPropertyValue("--sk-from"), "1");
  assert.equal(band.style.getPropertyValue("--sk-to"), "2");
  assert.equal(text(band.querySelector("[data-test=split-waiting]")), "1 vous attend");
  assert.equal(findAll("[data-test=board-column-todo], [data-test=board-column-work]").length, 2);
});

test("a band spans only the columns of its split", async () => {
  const { find } = await mount(Columns, props({ board: "flux", splits: [SPLIT(40, ["work"])] }));
  const band = find("[data-test=split-band]") as HTMLElement;
  assert.equal(band.style.getPropertyValue("--sk-from"), "2");
  assert.equal(band.style.getPropertyValue("--sk-to"), "2");
});

test("splits that overlap take rows of their own, in the two colours, each frame closed", async () => {
  const { findAll, find } = await mount(Columns, props({ board: "flux", splits: [SPLIT(40, ["todo", "work"]), SPLIT(41, ["work"])] }));
  const bands = findAll("[data-test=split-band]") as HTMLElement[];
  assert.deepEqual(bands.map((b) => [b.querySelector("[data-test=split-tag]")!.textContent, b.style.getPropertyValue("--sk-row"), b.getAttribute("data-tone")]),
    [["Carte mère 40", "1", "family"], ["Carte mère 41", "2", "family-2"]]);
  assert.deepEqual(bands.map((b) => b.hasAttribute("data-open")), [false, false]);
  assert.equal((find("[data-test=board-columns]") as HTMLElement).style.getPropertyValue("--sk-rows"), "3");
});

const sub = (id: number, word: PlacedActivity["word"] = "running", outcome = "") => ({ id, title: `Sous-carte ${id}`, state: "", column: "", outcome, word });
const SPLIT40: CardSplit = { parent: 40, title: "Graphe de cartes", cards: [sub(41, "done", "success"), sub(42), sub(43)], done: 1, total: 3, waiting: 0, columns: ["todo", "work"] };
const withGroups = (groups: { todo?: SplitGroup[]; work?: SplitGroup[] }, ordinary: Record<string, PlacedCard[]> = {}, grouped: Record<string, number> = {}): CardColumn[] => COLUMNS.map((c) => ({
  ...c, groups: groups[c.id as "todo" | "work"] ?? [],
  states: c.states.map((s) => ({ ...s, cards: ordinary[s.state] ?? [], grouped: grouped[s.state] ?? 0 })),
}));
const inState = (id: number, state: string) => { const p = placed(id, state, []); return p; };

test("a group is a halo above the column's own cards: the parent card in her meta tile, the sub-cards after her", async () => {
  const columns = withGroups({ todo: [{ parent: 40, here: 2, cards: [inState(40, "todo"), inState(42, "todo"), inState(43, "todo")] }] }, { todo: [placed(1, "todo")] });
  const { find, findAll } = await mount(Columns, props({ columns, splits: [SPLIT40] }));
  const col = find("[data-test=board-column-todo]")!;
  const halo = col.querySelector("[data-test=split-group]")!;
  assert.deepEqual([...halo.querySelectorAll("[data-test=board-card]")].map((c) => c.hasAttribute("data-meta")), [true, false, false]);
  assert.deepEqual([...halo.querySelectorAll(".cardtile__title")].map(text).slice(1), ["Carte 42", "Carte 43"]);
  assert.equal(halo.compareDocumentPosition(col.querySelector("[data-test=board-state-todo] [data-test=board-card]")!) & Node.DOCUMENT_POSITION_FOLLOWING, Node.DOCUMENT_POSITION_FOLLOWING);
  assert.equal(findAll("[data-test=board-card]").length, 4);
});

const subOf = (id: number, state: string) => { const p = inState(id, state); return { ...p, card: { ...p.card, parent: 40 } }; };

test("in a column that holds only sub-cards, no trace of their mother stands in for her: each says « ↑ n° 40 », a link to her page", async () => {
  const columns = withGroups({ work: [{ parent: 40, here: 1, cards: [subOf(41, "doing")] }] });
  const { find } = await mount(Columns, props({ columns, splits: [SPLIT40] }));
  const halo = find("[data-test=board-column-work] [data-test=split-group]")!;
  assert.deepEqual([...halo.querySelectorAll("[data-test=board-card-up]")].map((a) => [text(a), a.getAttribute("href")]), [["↑ n° 40", "/boards/flux/cards/40"]]);
  assert.equal(halo.querySelectorAll("[data-test=board-card][data-meta]").length, 0);
  assert.equal(find("[data-test=board-column-work] [data-test=split-state-empty]") === null, true);
});

test("a halo has the colour of its split's band row", async () => {
  const other: CardSplit = { ...SPLIT40, parent: 50, columns: ["work"] };
  const columns = withGroups({ work: [{ parent: 40, here: 1, cards: [inState(41, "doing")] }, { parent: 50, here: 1, cards: [inState(51, "doing")] }] });
  const { findAll } = await mount(Columns, props({ columns, splits: [SPLIT40, other] }));
  assert.deepEqual(findAll("[data-test=split-group]").map((g) => g.getAttribute("data-tone")), ["family", "family-2"]);
});

test("the halos come in the order the brick gives them, and no card is drawn twice", async () => {
  const columns = withGroups({ todo: [{ parent: 40, here: 1, cards: [inState(40, "todo"), inState(41, "todo")] }, { parent: 50, here: 1, cards: [inState(51, "todo")] }] }, { todo: [placed(1, "todo")] });
  const { findAll } = await mount(Columns, props({ columns, splits: [SPLIT40, { ...SPLIT40, parent: 50 }] }));
  assert.deepEqual(findAll("[data-test=split-group]").map((g) => g.getAttribute("aria-label")), ["Carte mère 40 : 1 sur 3 dans cette colonne", "Carte mère 50 : 1 sur 3 dans cette colonne"]);
  const titles = findAll("[data-test=board-card] .cardtile__title").map(text);
  assert.equal(new Set(titles).size, titles.length);
});

test("a state whose cards are all grouped above says nothing of them, and is not said empty; the pinned one keeps its note", async () => {
  const columns = withGroups({ work: [{ parent: 40, here: 2, cards: [inState(41, "doing"), inState(42, "doing")] }] }, {}, { doing: 2 });
  const { find } = await mount(Columns, props({ columns, splits: [SPLIT40], owed: [42] }));
  assert.equal(find("[data-test=board-state-doing] .columns__state-empty"), null);
  assert.equal(text(find("[data-test=board-state-review] .columns__state-empty")), "—");
  assert.equal(text(find("[data-test=split-group] [data-test=board-pinned-trace]")), "1 carte épinglée en tête");
});

test("a column of one state whose cards are all in its halo is not said empty", async () => {
  const columns = withGroups({ todo: [{ parent: 40, here: 1, cards: [inState(40, "todo"), inState(41, "todo")] }] }, {}, { todo: 2 });
  const { find } = await mount(Columns, props({ columns, splits: [SPLIT40] }));
  assert.equal(find("[data-test=board-state-todo] .columns__state-empty") === null, true);
});

test("in a halo that holds several of a column's states, each card names its own", async () => {
  const columns = withGroups({ work: [{ parent: 40, here: 2, cards: [inState(41, "doing"), inState(42, "review")] }] });
  const { findAll } = await mount(Columns, props({ columns, splits: [SPLIT40] }));
  assert.deepEqual(findAll("[data-test=split-group] [data-test=board-card-state]").map(text), ["En cours", "En revue"]);
});

test("a halo's tile is folded as its state's board says, and its fold is the page's", async () => {
  const columns = withGroups({ work: [{ parent: 40, here: 1, cards: [inState(41, "doing")] }] });
  const { find, emitted } = await mount(Columns, props({ columns, splits: [SPLIT40], folds: F(true) }));
  assert.equal(find("[data-test=split-group] [data-test=board-card]")!.hasAttribute("data-folded"), true);
  (find("[data-test=split-group] [aria-expanded=false]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.fold, [[41, false]]);
});

test("no halo folds and none has a way to be flattened: a board with no group draws its columns as before", async () => {
  const { find } = await mount(Columns, props({ board: "flux", splits: [SPLIT40] }));
  assert.equal(find("[data-test=split-group]") === null, true);
  assert.equal(find("[data-test=board-column-todo] [data-test=split-group], .splitgroup [aria-expanded]") === null, true);
});

test("only a board with a split is marked as one, for the mobile layout that snaps its columns", async () => {
  const columns = (find: (s: string) => Element | null) => find("[data-test=board-columns]")!.hasAttribute("data-split");
  assert.equal(columns((await mount(Columns, props())).find), false);
  assert.equal(columns((await mount(Columns, props({ board: "flux", splits: [SPLIT40] }))).find), true);
});

test("the halos of a column follow the rows of the bands, not the parents' numbers", async () => {
  const narrow: CardSplit = { ...SPLIT40, parent: 40, columns: ["work"] };
  const wide: CardSplit = { ...SPLIT40, parent: 41, columns: ["todo", "work"] };
  const columns = withGroups({ work: [{ parent: 40, here: 1, cards: [inState(42, "doing")] }, { parent: 41, here: 1, cards: [inState(43, "doing")] }] });
  const { findAll } = await mount(Columns, props({ columns, splits: [narrow, wide] }));
  assert.deepEqual(findAll("[data-test=split-band] [data-test=split-tag]").map(text), ["Carte mère 41", "Carte mère 40"]);
  assert.deepEqual(findAll("[data-test=split-group] [data-test=board-card]").map((c) => c.querySelector(".cardtile__title")!.textContent!.trim()), ["Carte 43", "Carte 42"]);
  assert.deepEqual(findAll("[data-test=split-group]").map((g) => g.getAttribute("data-tone")), ["family", "family-2"]);
});

test("a card shows the agent its activity names, as the page gives it, and a click on it emits the agent", async () => {
  const columns: CardColumn[] = [{ id: "todo", label: "À faire", count: 2, groups: [], drain: false, states: [{ state: "todo", label: "À faire", start: false, fold: false, grouped: 0, end: "", total: 0, lots: {}, cards: [
    placed(1, "todo", [], { handler: "id-1", handler_name: "card-1", handler_agent: "ravel", active: 1 }), placed(2, "todo", [], { handler: "id-2", handler_name: "card-2", handler_agent: "satie" }),
  ] }] }];
  const agents = { ravel: { id: "ravel", name: "Ravel", has_face: false, state: "au travail", presence: "working" as const } };
  const { findAll, emitted } = await mount(Columns, props({ columns, agents }));
  const [one, two] = findAll("[data-test=board-card]");
  assert.equal(text(one!.querySelector("[data-test=board-card-agent] b")), "Ravel");
  assert.equal(two!.querySelector("[data-test=board-card-agent]"), null);
  (one!.querySelector("[data-test=board-card-agent]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.agent, [["ravel"]]);
});

test("an agent at work is at work on the cards it runs on, and silent on the others", async () => {
  const columns: CardColumn[] = [{ id: "todo", label: "À faire", count: 2, groups: [], drain: false, states: [{ state: "todo", label: "À faire", start: false, fold: false, grouped: 0, end: "", total: 0, lots: {}, cards: [
    placed(1, "todo", [], { handler: "id-1", handler_name: "card-1", handler_agent: "ravel", active: 1 }), placed(2, "todo", [], { handler: "id-2", handler_name: "card-2", handler_agent: "ravel" }),
  ] }] }];
  const agents = { ravel: { id: "ravel", name: "Ravel", has_face: false, state: "au travail", presence: "working" as const } };
  const { findAll } = await mount(Columns, props({ columns, agents, presence: { working: "au travail", quiet: "silencieux" } }));
  const who = findAll("[data-test=board-card-agent]");
  assert.deepEqual(who.map((w) => w.getAttribute("data-presence")), ["working", "quiet"]);
  assert.deepEqual(who.map((w) => text(w.querySelector("span:not(.persona__face)"))), ["au travail", "silencieux"]);
});

test("the agents at work on a card are faces after its handler, those off the team link to their session, and a deposit's pill leads to its tab", async () => {
  const columns: CardColumn[] = [{ id: "todo", label: "À faire", count: 1, groups: [], drain: false, states: [{ state: "todo", label: "À faire", start: false, fold: false, grouped: 0, end: "", total: 0, lots: {}, cards: [
    placed(1, "todo", [], { handler: "id-1", handler_name: "card-1", handler_agent: "ravel", active: 3, deposited: [{ id: "plan", label: "Plan", count: 2, asked: "" }],
      at_work: [{ agent: "satie", agent_name: "satie", session: "s-satie" }, { agent: "zz", agent_name: "Zoé", session: "s-zz" }],
      participants: [{ agent: "satie", agent_name: "satie", session: "s-satie" }, { agent: "zz", agent_name: "Zoé", session: "s-zz" }] }),
  ] }] }];
  const agents = {
    ravel: { id: "ravel", name: "Ravel", has_face: false, state: "au travail", presence: "working" as const },
    satie: { id: "satie", name: "Satie", has_face: false, state: "silencieux", presence: "quiet" as const },
  };
  const { findAll, find, emitted } = await mount(Columns, props({ columns, agents, presence: { working: "au travail", quiet: "silencieux" }, depositTo: (c: { id: number }, type: string) => `/cards/${c.id}?vue=${type}` }));
  const faces = findAll("[data-test=board-card-face]");
  assert.deepEqual(faces.map((f) => f.getAttribute("aria-label")), ["Parler à Satie (au travail)", "Ouvrir la session de Zoé (hors équipe)"]);
  assert.equal(faces[1]!.getAttribute("href"), "/sessions/s-zz");
  (faces[0] as HTMLButtonElement).click();
  assert.deepEqual(emitted.agent, [["satie"]]);
  assert.equal(find(".cardtile__deposit")!.getAttribute("href"), "/cards/1?vue=plan");
});

test("the drain slot is drawn in the head of the columns that ask for it, before their limit, and in no other", async () => {
  const wrapper = defineComponent({ render: () => h(Columns, props(), {
    drain: (p: { column: CardColumn }) => h("i", { class: "slot-drain" }, p.column.id),
    limit: (p: { state: string }) => h("i", { class: "slot-limit" }, p.state),
  }) });
  const { find, findAll } = await mount(wrapper);
  assert.deepEqual(findAll(".slot-drain").map((e) => e.textContent), ["todo"]);
  assert.equal(find("[data-test=board-column-work] header .slot-drain"), null);
  const end = [...find("[data-test=board-column-todo] .columns__head-end")!.children].map((e) => e.className);
  assert.deepEqual(end.slice(0, 2), ["slot-drain", "slot-limit"]);
});

test("a column's title carries its full name as a tooltip, for when its head cuts it short beside the drain and the limit", async () => {
  const { find } = await mount(Columns, props());
  assert.equal(find("[data-test=board-column-todo] header b")!.getAttribute("title"), "À faire");
});

const pinned = (find: (s: string) => Element | null, col: string) => [...(find(`[data-test=board-column-${col}] [data-test=board-pinned]`)?.querySelectorAll("[data-test=board-card]") ?? [])].map((c) => text(c.querySelector(".cardtile__title")));

test("475:C1 the cards that await the Director are in a pinned block under the column's head, after the start slot; a column with none has no block", async () => {
  const wrapper = defineComponent({ render: () => h(Columns, props({ owed: [2] }), { start: () => h("button", { "data-test": "new" }, "Nouvelle carte") }) });
  const { find } = await mount(wrapper);
  assert.deepEqual(pinned(find, "work"), ["Carte 2"]);
  assert.equal(find("[data-test=board-column-todo] [data-test=board-pinned]"), null);
  const kids = [...find("[data-test=board-column-todo]")!.children];
  assert.ok(kids.some((k) => k.matches("[data-test=new]")));
  const withStart = defineComponent({ render: () => h(Columns, props({ owed: [1] }), { start: () => h("button", { "data-test": "new" }, "Nouvelle carte") }) });
  const col = (await mount(withStart)).find("[data-test=board-column-todo]")!;
  const order = [...col.children].map((k) => k.matches("[data-test=new]") ? "new" : k.matches("[data-test=board-pinned]") ? "pinned" : "");
  assert.ok(order.indexOf("new") >= 0 && order.indexOf("new") < order.indexOf("pinned"));
});

test("475:C2 a pinned card is drawn once, its state keeps a trace, and an emptied state shows the trace, not « — »", async () => {
  const { find, findAll } = await mount(Columns, props({ owed: [2] }));
  const titles = findAll("[data-test=board-card] .cardtile__title").map(text);
  assert.equal(new Set(titles).size, titles.length);
  assert.equal(text(find("[data-test=board-state-doing] .columns__state-empty")), "1 carte épinglée en tête");
  assert.equal(find("[data-test=board-state-doing] [data-test=board-card]"), null);
});

test("475:C3 in the block the halos' cards come first, in the order of the bands, then the states' cards", async () => {
  const columns = withGroups({ work: [{ parent: 40, here: 1, cards: [inState(42, "doing")] }, { parent: 41, here: 1, cards: [inState(43, "doing")] }] }, { doing: [placed(2, "doing")] });
  const narrow: CardSplit = { ...SPLIT40, parent: 40, columns: ["work"] };
  const wide: CardSplit = { ...SPLIT40, parent: 41, columns: ["todo", "work"] };
  const { find } = await mount(Columns, props({ columns, splits: [narrow, wide], owed: [2, 42, 43] }));
  assert.deepEqual(pinned(find, "work"), ["Carte 43", "Carte 42", "Carte 2"]);
});

test("475:C4 only the numbers of `owed` are pinned, whatever the card's word; no list, no block, no trace", async () => {
  const columns: CardColumn[] = [{ ...COLUMNS[1]!, states: [{ ...COLUMNS[1]!.states[0]!, cards: [placed(2, "doing", [], { word: "failed" }), placed(5, "doing", [], { word: "running" })] }, COLUMNS[1]!.states[1]!] }];
  const { find } = await mount(Columns, props({ columns, owed: [5] }));
  assert.deepEqual(pinned(find, "work"), ["Carte 5"]);
  const none = await mount(Columns, props({ columns }));
  assert.equal(none.find("[data-test=board-pinned]"), null);
  assert.equal(none.find("[data-test=board-pinned-trace]"), null);
});

test("475:C5 a card of `owed` the columns do not draw pins nothing, and breaks nothing", async () => {
  const { find } = await mount(Columns, props({ owed: [99] }));
  assert.equal(find("[data-test=board-pinned]"), null);
  assert.equal(find("[data-test=board-pinned-trace]"), null);
});

test("475:C6 a sub-card at the Director pins and her halo keeps a trace; the mother pins as an ordinary tile", async () => {
  const columns = withGroups({ work: [{ parent: 40, here: 2, cards: [inState(41, "doing"), inState(42, "doing")] }] });
  const sub42 = await mount(Columns, props({ columns, splits: [SPLIT40], owed: [42] }));
  assert.deepEqual(pinned(sub42.find, "work"), ["Carte 42"]);
  assert.equal(text(sub42.find("[data-test=split-group] [data-test=board-pinned-trace]")), "1 carte épinglée en tête");
  const mother = withGroups({ work: [{ parent: 40, here: 1, cards: [{ ...placed(40, "doing", [], { word: "awaits" }) }, inState(41, "doing")] }] });
  const m = await mount(Columns, props({ columns: mother, splits: [SPLIT40], owed: [40] }));
  const tile = m.find("[data-test=board-pinned] [data-test=board-card]")!;
  assert.equal(tile.hasAttribute("data-meta"), false);
  assert.equal(tile.getAttribute("data-activity"), "awaits");
  assert.equal(m.find("[data-test=split-group] [data-meta]"), null);
  assert.ok(m.find("[data-test=split-group] [data-test=board-pinned-trace]"));
});

test("475:C7 a card that leaves `owed` takes its place back, and the block and the trace follow", async () => {
  const { find, set } = await mount(Columns, props({ owed: [2] }));
  assert.ok(find("[data-test=board-pinned]"));
  await set({ owed: [] });
  assert.ok(find("[data-test=board-state-doing] [data-test=board-card]"));
  assert.equal(find("[data-test=board-pinned]"), null);
  assert.equal(find("[data-test=board-pinned-trace]"), null);
});

test("475:C8 a pinned card stays folded, its fold names its number, and in a column of several states it names its state", async () => {
  const folded = await mount(Columns, props({ owed: [2], folds: F(true) }));
  const tile = folded.find("[data-test=board-pinned] [data-test=board-card]")!;
  assert.equal(tile.hasAttribute("data-folded"), true);
  (tile.querySelector("[aria-expanded=false]") as HTMLButtonElement).click();
  assert.deepEqual(folded.emitted.fold, [[2, false]]);
  const open = await mount(Columns, props({ owed: [2] }));
  assert.equal(text(open.find("[data-test=board-pinned] [data-test=board-card-state]")), "En cours");
});

test("475:C9 a stray at the Director comes first of the strays", async () => {
  const { find } = await mount(Columns, props({ strays: [placed(3, "gone"), placed(4, "gone")], owed: [4] }));
  assert.deepEqual([...find("[data-test=board-strays]")!.querySelectorAll(".cardtile__title")].map(text), ["Carte 4", "Carte 3"]);
});

test("475:C10 without search, every card of `owed` is drawn once, pinned or first of the strays: as many as the pill counts", async () => {
  const columns = withGroups({ work: [{ parent: 40, here: 1, cards: [inState(41, "doing")] }] }, { todo: [placed(1, "todo")] });
  const { find, findAll } = await mount(Columns, props({ columns, splits: [SPLIT40], strays: [placed(3, "gone"), placed(4, "gone")], owed: [1, 41, 4] }));
  const inBlocks = findAll("[data-test=board-pinned] [data-test=board-card]").length;
  const first = find("[data-test=board-strays] [data-test=board-card] .cardtile__title");
  assert.equal(inBlocks, 2);
  assert.equal(text(first), "Carte 4");
  assert.equal(inBlocks + 1, 3);
  const titles = findAll("[data-test=board-card] .cardtile__title").map(text);
  assert.equal(new Set(titles).size, titles.length);
});

test("the mark slot reaches every tile with its card: the halo, the states, the strays", async () => {
  const columns = withGroups({ todo: [{ parent: 40, here: 2, cards: [inState(40, "todo"), inState(42, "todo")] }] }, { todo: [placed(1, "todo")] });
  const slots = { mark: ({ card }: { card: { id: number } }) => h("i", { "data-test": "mark" }, String(card.id)) };
  const { findAll } = await mount(Columns, props({ columns, splits: [SPLIT40], strays: [placed(9, "ailleurs")] }), slots);
  const tiles = findAll("[data-test=board-card]").filter((t) => !t.hasAttribute("data-meta"));
  assert.deepEqual(tiles.map((t) => t.querySelector("[data-test=mark]")?.textContent), ["42", "1", "9"]);
});

test("497:C2 the cards of a column are linked in the order columnOrder gives, the one the card page walks", async () => {
  const columns: CardColumn[] = [{ id: "work", label: "Travail", count: 5, drain: false, groups: [{ parent: 10, cards: [placed(11, "doing"), placed(12, "doing")] } as SplitGroup], states: [
    { state: "doing", label: "En cours", start: false, fold: false, grouped: 0, end: "", total: 0, lots: {}, cards: [placed(4, "doing"), placed(3, "doing")] },
    { state: "review", label: "En revue", start: false, fold: false, grouped: 0, end: "", total: 0, lots: {}, cards: [placed(2, "review")] },
  ] }];
  const owed = [2, 12];
  const { findAll } = await mount(Columns, props({ columns, owed }));
  const hrefs = findAll("[data-test=board-column-work] [data-test=board-card]").map((c) => c.querySelector("a")!.getAttribute("href"));
  const order = columnOrder({ columns, splits: [] }, "work", owed).map((p) => `/boards/flux/cards/${p.card.id}`);
  assert.deepEqual(order, ["12", "2", "11", "4", "3"].map((n) => `/boards/flux/cards/${n}`));
  assert.deepEqual(hrefs, order);
});

test("the board rests: a tick of the page's clock that changes no word draws no tile again, one that does draws only the tile it changed", async () => {
  const at = ref(Date.parse("2026-11-09T12:00:00Z"));
  const since = (iso: string): Partial<PlacedActivity> => ({ word: "running", since: iso, handler: "h1", handler_name: "Tri" });
  const columns: CardColumn[] = [{ id: "work", label: "Travail", count: 2, groups: [], drain: false, states: [
    { state: "doing", label: "En cours", start: false, fold: false, grouped: 0, end: "", total: 0, lots: {}, cards: [placed(1, "doing", [], since("2026-11-09T10:00:00Z")), placed(2, "doing", [], since("2026-11-09T11:58:30Z"))] },
  ] }];
  const { findAll, updates } = await mount(Columns, props({ columns, clock: () => at.value }));
  const words = () => findAll(".cardtile__since").map((s) => text(s));
  assert.deepEqual(words(), ["depuis 2 h", "depuis 1 min"]);
  updates();
  at.value += 1000;   // 2 h and 1 min still
  await nextTick();
  assert.deepEqual(updates(), {});
  at.value += 30_000;   // the second card's 1 min becomes 2 min
  await nextTick();
  assert.deepEqual([updates(), words()], [{ CardTile: 1 }, ["depuis 2 h", "depuis 2 min"]]);
});

test("a read that changed one card draws its tile alone: the others keep their rows, their faces and their deposit's link", async () => {
  const agents = { ravel: { id: "ravel", name: "Ravel", has_face: false, state: "au travail", presence: "working" as const }, faure: { id: "faure", name: "Fauré", has_face: false, state: "au travail", presence: "working" as const } };
  const delegated = [{ agent: "faure", agent_name: "Fauré", session: "s-2" }] as PlacedActivity["participants"];   // a face beside the handler's, on the card that changes
  const read = (title: string): CardColumn[] => [{ id: "todo", label: "À faire", count: 2, groups: [], drain: false, states: [{ state: "todo", label: "À faire", start: false, fold: false, grouped: 0, end: "", total: 0, lots: {}, cards: [
    placed(1, "todo", [], { handler: "id-1", handler_name: "card-1", handler_agent: "ravel", active: 1, deposited: [{ id: "plan", label: "Plan", count: 1, asked: "" }] }),
    { ...placed(2, "todo", [], { handler: "id-2", handler_name: "card-2", handler_agent: "ravel", participants: delegated, deposited: [{ id: "plan", label: "Plan", count: 1, asked: "" }] }), title_provisional: title === "" },
  ] }] }];
  const first = read("");
  const { set, updates, findAll } = await mount(ColumnsFixture, props({ columns: first, agents, depositTo: (c: { id: number }, type: string) => `/cards/${c.id}?vue=${type}` }));
  updates();
  await set({ columns: keepSame(first, read("titled")) });
  const drawn = updates();
  assert.deepEqual([drawn.Columns, drawn.CardTile, drawn.PersonaFace], [1, 1, undefined]);   // the changed tile alone, and none of the faces, its own included
  assert.equal(findAll("[data-test=board-card-face]").length, 1);
  assert.deepEqual(findAll("[data-test=board-card]").map((c) => c.hasAttribute("data-provisional")), [false, false]);
});

// ---- Lanes: the board cut by lot (card 597) ----
const inLot = (p: PlacedCard, lot: string): PlacedCard => ({ ...p, card: { ...p.card, lot } });
const laneColumns = (): CardColumn[] => [
  { id: "todo", label: "À faire", count: 3, groups: [], drain: false, states: [
    { state: "todo", label: "À faire", start: true, fold: false, grouped: 0, end: "", total: 0, lots: {}, cards: [inLot(placed(1, "todo"), "1.0"), inLot(placed(2, "todo"), "2.0"), placed(3, "todo")] },
  ] },
  { id: "work", label: "Travail", count: 2, groups: [{ parent: 40, here: 2, cards: [inLot(placed(40, "doing"), "1.0"), inLot(placed(41, "doing"), "1.0"), inLot(placed(42, "doing"), "2.0")] }], drain: false, states: [
    { state: "doing", label: "En cours", start: false, fold: false, grouped: 3, end: "", total: 0, lots: {}, cards: [inLot(placed(4, "doing"), "2.0")] },
    { state: "review", label: "En revue", start: false, fold: false, grouped: 0, end: "", total: 0, lots: {}, cards: [] },
  ] },
  { id: "done", label: "Livré", count: 8, groups: [], drain: false, states: [
    { state: "done", label: "Livré", start: false, fold: false, grouped: 0, end: "done", total: 8, lots: { "1.0": 5, "2.0": 2, "": 1 }, cards: [inLot(placed(5, "done"), "1.0"), inLot(placed(6, "done"), "2.0")] },
  ] },
];
const lane = (lot: string, more = {}) => ({ lot, landed: false, count: 1, owed: 0, folded: false, ...more });
const LANES = [lane("1.0"), lane("2.0"), lane("")];
const lanesProps = (more = {}) => props({ columns: laneColumns(), lanes: LANES, splits: [{ ...SPLIT40, columns: ["work"] }], stateTo: (state: string, lot?: string) => (lot === "" ? "" : `/boards/flux/states/${state}${lot ? `?lot=${lot}` : ""}`), ...more });
const cardIds = (find: (s: string) => unknown, findAll: (s: string) => Element[]) => findAll("[data-test=board-card]").map((c) => c.querySelector(".cardtile__title")!.textContent!.replace("Carte ", "")).map(Number).sort((a, b) => a - b);

test("597:C4 every card drawn in columns is drawn in lanes, once, in the lane of its lot", async () => {
  const columns = await mount(Columns, props({ columns: laneColumns(), splits: [{ ...SPLIT40, columns: ["work"] }] }));
  const inColumns = cardIds(columns.find, columns.findAll);
  columns.unmount();
  const { find, findAll } = await mount(Columns, lanesProps({ slots: undefined }));
  const inLanes = cardIds(find, findAll);
  assert.deepEqual(inLanes, inColumns);
  assert.equal(new Set(inLanes).size, inLanes.length);
  const laneOf = (n: number) => [...findAll("[data-test=board-card]")].find((c) => c.querySelector(".cardtile__title")!.textContent === `Carte ${n}`)!.closest("[data-lane]")!.getAttribute("data-lane");
  assert.deepEqual([1, 2, 3, 4, 5, 6, 40, 41, 42].map(laneOf), ["1.0", "2.0", "", "2.0", "1.0", "2.0", "1.0", "1.0", "2.0"]);
});

test("597:C2 by lanes, one head per column stands above them, and no cell has a head of its own", async () => {
  const { find, findAll } = await mount(Columns, lanesProps());
  assert.deepEqual(findAll(".columns__track > .columns__headcell .columns__head b").map(text), ["À faire", "Travail", "Livré"]);
  assert.equal(findAll(".columns [data-lane] .columns__head").length, 0);
  // a column of two states carries a line each in its head, an end state its « voir les 8 » there
  assert.deepEqual(findAll("[data-test=board-head-state-doing], [data-test=board-head-state-review]").map(text), ["En cours", "En revue"]);
  assert.equal(text(find(".columns__track [data-test=board-state-all-done]")), "voir les 8");
});

test("a folded lane draws its head and no cell", async () => {
  const { find, findAll } = await mount(Columns, lanesProps({ lanes: [lane("1.0", { folded: true }), lane("2.0"), lane("")] }));
  assert.equal(find("[data-lane=\"1.0\"]"), null);
  assert.ok(find("[data-lane=\"2.0\"]"));
  assert.equal(findAll("[data-lane-head]").length, 3);
});

test("a lane's end cell links « voir les N » on its lot, without a link where the page has none", async () => {
  const { find } = await mount(Columns, lanesProps());
  const see = (lot: string) => find(`[data-lane="${lot}"][data-test=board-column-done] [data-test^=board-state-]:is(a, .columns__state-total)`);
  assert.equal(text(see("1.0")), "voir les 5");
  assert.equal(see("1.0")!.getAttribute("href"), "/boards/flux/states/done?lot=1.0");
  assert.equal(text(see("")), "1");
  assert.equal(see("")!.getAttribute("href"), null);
});

test("the start slot is drawn once, above the lanes, in the column of the birth state", async () => {
  const wrapper = defineComponent({ render: () => h(Columns, lanesProps(), { start: () => h("button", { "data-test": "new" }, "Nouvelle carte") }) });
  const { findAll, find } = await mount(wrapper);
  assert.equal(findAll("[data-test=new]").length, 1);
  assert.ok(find(".columns__start [data-test=new]"));
});

test("the lane slot is drawn once a lane, with its lane", async () => {
  const wrapper = defineComponent({ render: () => h(Columns, lanesProps(), { lane: ({ lane: l }: { lane: { lot: string } }) => h("i", { "data-test": "head" }, l.lot) }) });
  const { findAll } = await mount(wrapper);
  assert.deepEqual(findAll("[data-test=head]").map(text), ["1.0", "2.0", ""]);
});

test("a scroll of the cells carries the heads' track along", async () => {
  const { find } = await mount(Columns, lanesProps());
  const grid = find(".columns")! as HTMLElement;
  Object.defineProperty(grid, "scrollLeft", { value: 40, configurable: true });
  fire(grid, "scroll");
  assert.equal((find(".columns__track") as HTMLElement).style.transform, "translateX(-40px)");
});

test("heads born while the cells are already scrolled start at their offset", async () => {
  const { find, set } = await mount(Columns, lanesProps({ lanes: undefined }));
  Object.defineProperty(find(".columns")!, "scrollLeft", { value: 40, configurable: true });
  await set({ lanes: LANES });
  assert.equal((find(".columns__track") as HTMLElement).style.transform, "translateX(-40px)");
});

const one = (cards: PlacedCard[]): CardColumn[] => [{ id: "todo", label: "À faire", count: cards.length, groups: [], drain: false, states: [
  { state: "todo", label: "À faire", start: true, fold: false, grouped: 0, end: "", total: 0, lots: {}, cards },
] }];
const titles = (els: Element[]) => els.map((e) => text(e.querySelector(".cardtile__title")));

test("641:C9 a card whose blockers all wait too is folded on one line, after those that move", async () => {
  const far = { ...placed(1, "todo", [], { word: "blocked" }), blockers: [{ id: 2, state: "À faire", tone: "blocked" as const }] };
  const near = { ...placed(2, "todo", [], { word: "blocked" }), blockers: [{ id: 3, state: "Travail", tone: "working" as const }] };
  const { findAll } = await mount(Columns, props({ columns: one([far, near]) }));
  assert.deepEqual(titles(findAll("[data-test=board-card]")), ["Carte 2", "Carte 1"]);
  assert.deepEqual(findAll("[data-test=board-card]").map((c) => c.hasAttribute("data-folded")), [false, true]);
});

test("641:C9 among the pinned cards, when a verdict frees others, they stand in the order the brick lists what is owed", async () => {
  const frees = { ...placed(2, "todo", [], { word: "awaits" }), unblocks: [{ id: 9, still: [] }] };
  const { findAll } = await mount(Columns, props({ columns: one([placed(1, "todo", [], { word: "awaits" }), frees]), owed: [2, 1] }));
  assert.deepEqual(titles(findAll("[data-test=board-pinned] [data-test=board-card]")), ["Carte 2", "Carte 1"]);
});

/** No tile comes near the screen while the test runs: what is drawn whole was so at once. */
function noneNear(t: TestContext) {
  const before = globalThis.IntersectionObserver;
  t.after(() => { globalThis.IntersectionObserver = before; });
  Object.assign(globalThis, { IntersectionObserver: class { observe() { /* none comes near */ } unobserve() { /* none did */ } disconnect() { /* nothing held */ } } });
}

test("a long state draws its first cards whole and the others by their title, all of them there", async (t) => {
  noneNear(t);
  const cards = Array.from({ length: 30 }, (_, i) => placed(i + 1, "todo"));
  const m = await mount(Columns, { columns: [{ id: "todo", label: "À faire", drain: false, states: [{ state: "todo", label: "À faire", start: false, fold: false, cards, grouped: 0, end: "", total: 30, lots: {} }], count: 30, groups: [] }], strays: [], busy: false, cardTo: (c: { id: number }) => `/cards/${c.id}`, sessionTo: (id: string) => `/s/${id}` });
  assert.equal(m.findAll("[data-test=board-card]").length, 30);
  assert.equal(m.findAll("[data-test=board-card] .cardtile__skeleton").length, 6);
  assert.equal(m.findAll("[data-far] .cardtile__title").at(-1)!.getAttribute("href"), "/cards/30");
  m.unmount();
});

test("a column's tiles are drawn whole from its head down, whatever state they are at, and each column has its own", async (t) => {
  noneNear(t);
  const state = (id: string, fold: boolean, n: number, from: number) => ({ state: id, label: id, start: false, fold, cards: Array.from({ length: n }, (_, i) => placed(from + i, id)), grouped: 0, end: "" as const, total: n, lots: {} });
  const column = (id: string, states: ReturnType<typeof state>[]) => ({ id, label: id, drain: false, states, count: 1, groups: [] });
  const m = await mount(Columns, { columns: [column("a", [state("todo", false, 4, 1), state("seen", true, 40, 100)]), column("b", [state("done", true, 40, 200)])], strays: [], busy: false, cardTo: (c: { id: number }) => `/cards/${c.id}`, sessionTo: (id: string) => `/s/${id}` });
  const whole = m.findAll("[data-test=board-card]:not([data-far]) .cardtile__title").map((a) => Number(a.getAttribute("href")!.split("/")[2]));
  assert.deepEqual([whole.filter((n) => n < 100).length, whole.filter((n) => n >= 100 && n < 200).length, whole.filter((n) => n >= 200).length], [4, 10, 30], "four open ones are as high as twenty folded");
  m.unmount();
});

test("each lane draws its first tiles whole, those owed to the Director counted at its head, and so do the cards set apart", async (t) => {
  noneNear(t);
  const forty = (from: number, lot: string) => Array.from({ length: 40 }, (_, i) => inLot(placed(from + i, "todo"), lot));
  const columns: CardColumn[] = [{ id: "todo", label: "À faire", count: 80, groups: [], drain: false, states: [{ state: "todo", label: "À faire", start: false, fold: false, grouped: 0, end: "", total: 0, lots: {}, cards: [...forty(1, "1.0"), ...forty(101, "2.0")] }] }];
  const upTo = (from: number, n: number) => Array.from({ length: n }, (_, i) => from + i);
  const m = await mount(Columns, props({ columns, lanes: [lane("1.0"), lane("2.0")], strays: forty(201, ""), folds: F(true), owed: [39, 40, ...upTo(101, 40)] }));
  const whole = m.findAll("[data-test=board-card]:not([data-far]) .cardtile__title").map((a) => Number(a.getAttribute("href")!.split("/").at(-1)));
  assert.deepEqual(whole.toSorted((a, b) => a - b), [...upTo(1, 28), 39, 40, ...upTo(101, 30), ...upTo(201, 30)]);
  m.unmount();
});
