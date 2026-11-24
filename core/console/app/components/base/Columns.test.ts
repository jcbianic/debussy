import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import type { PlacedActivity, CardColumn, PlacedMove, PlacedCard, TileFolds } from "../../utils/tile.ts";
import { defineComponent, h } from "vue";
import type { CardSplit, SplitGroup } from "../../utils/split.ts";
import Columns from "./Columns.vue";

const LABELS: Record<string, string> = { todo: "À faire", doing: "En cours", review: "En revue" };
/** A move to `state`, refused with `why` (empty: admitted), as the brick judged it. */
const move = (state: string, why = ""): PlacedMove => ({ state, label: LABELS[state] ?? state, refused: why });
const quiet: PlacedActivity = { word: "manual", since: "", late: false, stalled: false, handler: "", handler_name: "", handler_agent: "", active: 0, at_work: [], cost_usd: 0, deposited: [], progress: "", progress_at: "", turn: 0, paused: false, paused_since: "", paused_reason: "", waits_for: "", waits_on: "", kept_by: "", failure: "", quota_cut_at: "", missed: [], jobs: [] };
const placed = (id: number, at: string, moves: PlacedMove[], awaited: PlacedCard["awaited"] = [], activity: Partial<PlacedActivity> = {}): PlacedCard => ({
  card: { id, title: `Carte ${id}`, state: at, state_at: "", board: "flux", board_name: "Flux", brief: "", brief_files: [], requester: "director", requester_name: "director", created_at: "", updated_at: "", archived_at: null, type: "", issue: "", issue_url: "", routine: "", parent: 0 },
  activity: { ...quiet, ...activity }, moves, awaited, waiting: [], outcome: "", title_provisional: false,
});
const F = (x: Partial<TileFolds> = {}): TileFolds => ({ dense: false, splits: {}, cards: {}, ...x });
const COLUMNS: CardColumn[] = [
  { id: "todo", label: "À faire", count: 1, groups: [], states: [
    { state: "todo", label: "À faire", start: true, fold: false, grouped: 0, end: "", total: 0, cards: [placed(1, "todo", [move("doing"), move("review", "pas depuis todo")])] },
  ] },
  { id: "work", label: "Travail", count: 1, groups: [], states: [
    { state: "doing", label: "En cours", start: false, fold: false, grouped: 0, end: "", total: 0, cards: [placed(2, "doing", [move("todo"), move("review")])] },
    { state: "review", label: "En revue", start: false, fold: false, grouped: 0, end: "", total: 0, cards: [] },
  ] },
];
/** The page names the links: a card's page on its board, and a session's page by its id. */
const props = (more = {}) => ({
  columns: COLUMNS, strays: [], busy: false, cardTo: (c: { board: string; id: number }) => `/boards/${c.board}/cards/${c.id}`, sessionTo: (id: string) => `/sessions/${id}`, ...more,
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
  const { findAll } = await mount(Columns, props({ cardTo: (c: { board: string; id: number }) => `/else/${c.id}` }));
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
  await set({ strays: [placed(3, "gone", [move("todo")]), placed(4, "", [move("todo")])] });
  const strays = [...find("[data-test=board-strays]")!.querySelectorAll("[data-test=board-card-state]")].map(text);
  assert.deepEqual(strays, ["gone", "sans état"]);
});

test("a card shows what it awaits, as its board names it, and nothing when it awaits nothing", async () => {
  const validation = { id: "validation", label: "Validation", on: ["demo"], options: [{ id: "ok", label: "Validé", green: true, note: false }] };
  const columns: CardColumn[] = [{ id: "review", label: "En revue", count: 2, groups: [], states: [
    { state: "review", label: "En revue", start: true, fold: false, grouped: 0, end: "", total: 0, cards: [placed(1, "review", [], [validation], { word: "awaits" }), placed(2, "review", [])] },
  ] }];
  const { findAll } = await mount(Columns, props({ columns }));
  assert.deepEqual(findAll("[data-test=board-card-message]").map(text), ["attend : Validation"]);
});

test("each card is drawn as it is doing, and its relaunch is the page's to do", async () => {
  const failed = placed(2, "doing", [move("todo")], [], { word: "failed", handler: "id-2", handler_name: "card-2" });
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
  assert.deepEqual(await lines({ folds: F({ dense: true }) }), [true, true]);
  assert.deepEqual(await lines({ folds: F({ dense: true, cards: { 2: false } }) }), [true, false]);
  assert.deepEqual(await lines({ folds: F({ cards: { 1: true } }) }), [true, false]);
  const { find, emitted } = await mount(Columns, props());
  (find("[aria-expanded=true]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.fold, [[1, true]]);
});

test("a state its board folds shows its cards folded by default, which the reader may still unfold one by one", async () => {
  const columns: CardColumn[] = [{ ...COLUMNS[1]!, states: [{ ...COLUMNS[1]!.states[0]!, fold: true }, COLUMNS[1]!.states[1]!] }];
  const lines = async (more = {}) => (await mount(Columns, props({ columns, ...more }))).findAll("[data-test=board-card]").map((c) => c.hasAttribute("data-folded"));
  assert.deepEqual(await lines(), [true]);
  assert.deepEqual(await lines({ folds: F({ cards: { 2: false } }) }), [false]);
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
  const columns: CardColumn[] = [{ id: "review", label: "En revue", count: 1, groups: [], states: [
    { state: "review", label: "En revue", start: true, fold: false, grouped: 0, end: "", total: 0, cards: [placed(7, "review", [], [validation], { word: "awaits" })] },
  ] }];
  const { find, emitted } = await mount(Columns, props({ columns }));
  (find("[data-test=board-decide]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.decide, [[7]]);
});

test("a card's keeper is told by its tile, and the page is told by the columns", async () => {
  const kept = placed(2, "doing", [move("todo")], [], { word: "idle", stalled: true, kept_by: "task-flux-1", handler: "id-2", handler_name: "card-2" });
  const columns: CardColumn[] = [{ ...COLUMNS[1]!, states: [{ ...COLUMNS[1]!.states[0]!, cards: [kept] }] }];
  const { find, emitted } = await mount(Columns, props({ columns }));
  (find("[data-test=board-card-keeper]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.keeper, [[2, "task-flux-1"]]);
});

/** A split of the board's columns `todo` and `work` (the first and the last), as the brick reads it. */
const SPLIT = (parent: number, columns: string[]): CardSplit => ({ parent, title: `Mère ${parent}`, cards: [], done: 0, total: 2, waiting: 1, columns });

test("a board with no split draws no band", async () => {
  const { find } = await mount(Columns, props({ board: "flux" }));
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

/** A column of the board holding groups: its states (`todo`, `doing`), the cards at them (`cards`), and the groups above them. */
const sub = (id: number, word: PlacedActivity["word"] = "running", outcome = "") => ({ id, title: `Sous-carte ${id}`, state: "", column: "", outcome, word });
const SPLIT40: CardSplit = { parent: 40, title: "Graphe de cartes", cards: [sub(41, "done", "success"), sub(42), sub(43)], done: 1, total: 3, waiting: 0, columns: ["todo", "work"] };
const withGroups = (groups: { todo?: SplitGroup[]; work?: SplitGroup[] }, ordinary: Record<string, PlacedCard[]> = {}, grouped: Record<string, number> = {}): CardColumn[] => COLUMNS.map((c) => ({
  ...c, groups: groups[c.id as "todo" | "work"] ?? [],
  states: c.states.map((s) => ({ ...s, cards: ordinary[s.state] ?? [], grouped: grouped[s.state] ?? 0 })),
}));
const inState = (id: number, state: string) => { const p = placed(id, state, []); return p; };

test("a group is a halo above the column's own cards: « k sur M ici », the parent card in her meta tile, the sub-cards after her", async () => {
  const columns = withGroups({ todo: [{ parent: 40, here: 2, cards: [inState(40, "todo"), inState(42, "todo"), inState(43, "todo")] }] }, { todo: [placed(1, "todo", [])] });
  const { find, findAll } = await mount(Columns, props({ columns, board: "flux", splits: [SPLIT40] }));
  const col = find("[data-test=board-column-todo]")!;
  const halo = col.querySelector("[data-test=split-group]")!;
  assert.equal(text(halo.querySelector("[data-test=split-here]")), "2 sur 3 ici");
  assert.deepEqual([...halo.querySelectorAll("[data-test=board-card]")].map((c) => c.hasAttribute("data-meta")), [true, false, false]);
  assert.deepEqual([...halo.querySelectorAll(".cardtile__title")].map(text).slice(1), ["Carte 42", "Carte 43"]);
  assert.equal(halo.querySelector("[data-test=split-ghost]") === null, true);
  // the ordinary card is under the halo, not in it
  assert.equal(halo.compareDocumentPosition(col.querySelector("[data-test=board-state-todo] [data-test=board-card]")!) & Node.DOCUMENT_POSITION_FOLLOWING, Node.DOCUMENT_POSITION_FOLLOWING);
  assert.equal(findAll("[data-test=board-card]").length, 4);
});

test("in a column that holds only sub-cards, the parent card's ghost stands in her place", async () => {
  const columns = withGroups({ work: [{ parent: 40, here: 1, cards: [inState(41, "doing")] }] });
  const { find } = await mount(Columns, props({ columns, board: "flux", splits: [SPLIT40] }));
  const halo = find("[data-test=board-column-work] [data-test=split-group]")!;
  assert.equal(halo.querySelector("[data-test=split-ghost]")!.getAttribute("href"), "/boards/flux/cards/40");
  assert.equal(text(halo.querySelector("[data-test=split-ghost-count]")), "1/3");
  assert.equal(halo.querySelectorAll("[data-test=board-card][data-meta]").length, 0);
  assert.equal(find("[data-test=board-column-work] [data-test=split-state-empty]") === null, true);
});

test("a halo has the colour of its split's band row", async () => {
  const other: CardSplit = { ...SPLIT40, parent: 50, columns: ["work"] };
  const columns = withGroups({ work: [{ parent: 40, here: 1, cards: [inState(41, "doing")] }, { parent: 50, here: 1, cards: [inState(51, "doing")] }] });
  const { findAll } = await mount(Columns, props({ columns, board: "flux", splits: [SPLIT40, other] }));
  assert.deepEqual(findAll("[data-test=split-group]").map((g) => g.getAttribute("data-tone")), ["family", "family-2"]);
});

test("the halos come in the order the brick gives them, and no card is drawn twice", async () => {
  const columns = withGroups({ todo: [{ parent: 40, here: 1, cards: [inState(40, "todo"), inState(41, "todo")] }, { parent: 50, here: 1, cards: [inState(51, "todo")] }] }, { todo: [placed(1, "todo", [])] });
  const { findAll } = await mount(Columns, props({ columns, board: "flux", splits: [SPLIT40, { ...SPLIT40, parent: 50 }] }));
  assert.deepEqual(findAll("[data-test=split-group-parent]").map(text), ["n° 40", "n° 50"]);
  const titles = findAll("[data-test=board-card] .cardtile__title").map(text);
  assert.equal(new Set(titles).size, titles.length);
});

test("where a state has sub-cards grouped above, it points up to them, with their parent card", async () => {
  const columns = withGroups({ work: [{ parent: 40, here: 2, cards: [inState(41, "doing"), inState(42, "doing")] }] }, {}, { doing: 2 });
  const { find } = await mount(Columns, props({ columns, board: "flux", splits: [SPLIT40] }));
  assert.equal(text(find("[data-test=board-state-doing] [data-test=split-above]")), "2 plus haut, avec leur mère");
  assert.equal(find("[data-test=board-state-doing] .columns__state-empty:not([data-test=split-above])") === null, true);   // not the « — » of an empty state
  assert.equal(find("[data-test=board-state-review] [data-test=split-above]") === null, true);
});

test("a single grouped sub-card points up to her parent card", async () => {
  const columns = withGroups({ work: [{ parent: 40, here: 1, cards: [inState(41, "doing")] }] }, {}, { doing: 1 });
  const { find } = await mount(Columns, props({ columns, board: "flux", splits: [SPLIT40] }));
  assert.equal(text(find("[data-test=split-above]")), "1 plus haut, avec sa mère");
});

test("a column that has one state does not point up to its own halo", async () => {
  const columns = withGroups({ todo: [{ parent: 40, here: 1, cards: [inState(40, "todo"), inState(41, "todo")] }] }, {}, { todo: 2 });
  const { find } = await mount(Columns, props({ columns, board: "flux", splits: [SPLIT40] }));
  assert.equal(find("[data-test=split-above]") === null, true);
  assert.equal(find("[data-test=board-state-todo] .columns__state-empty") === null, true);
});

test("in a halo that holds several of a column's states, each card names its own", async () => {
  const columns = withGroups({ work: [{ parent: 40, here: 2, cards: [inState(41, "doing"), inState(42, "review")] }] });
  const { findAll } = await mount(Columns, props({ columns, board: "flux", splits: [SPLIT40] }));
  assert.deepEqual(findAll("[data-test=split-group] [data-test=board-card-state]").map(text), ["En cours", "En revue"]);
});

test("a halo's tile is folded as its state's board says, and its fold is the page's", async () => {
  const columns = withGroups({ work: [{ parent: 40, here: 1, cards: [inState(41, "doing")] }] });
  const { find, emitted } = await mount(Columns, props({ columns, board: "flux", splits: [SPLIT40], folds: F({ dense: true }) }));
  assert.equal(find("[data-test=split-group] [data-test=board-card]")!.hasAttribute("data-folded"), true);
  (find("[data-test=split-group] [aria-expanded=false]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.fold, [[41, false]]);
});

test("no halo folds and none has a way to be flattened: a board with no group draws its columns as before", async () => {
  const { find } = await mount(Columns, props({ board: "flux", splits: [SPLIT40] }));
  assert.equal(find("[data-test=split-group]") === null, true);
  assert.equal(find("[data-test=split-above]") === null, true);
  assert.equal(find("[data-test=board-column-todo] [data-test=split-group], .splitgroup [aria-expanded]") === null, true);
});

test("only a board with a split is marked as one, for the mobile layout that snaps its columns", async () => {
  const columns = (find: (s: string) => Element | null) => find("[data-test=board-columns]")!.hasAttribute("data-split");
  assert.equal(columns((await mount(Columns, props({ board: "flux" }))).find), false);
  assert.equal(columns((await mount(Columns, props({ board: "flux", splits: [SPLIT40] }))).find), true);
});

test("the halos of a column follow the rows of the bands, not the parents' numbers", async () => {
  const narrow: CardSplit = { ...SPLIT40, parent: 40, columns: ["work"] };
  const wide: CardSplit = { ...SPLIT40, parent: 41, columns: ["todo", "work"] };   // the widest band is on top, whatever its number
  const columns = withGroups({ work: [{ parent: 40, here: 1, cards: [inState(42, "doing")] }, { parent: 41, here: 1, cards: [inState(43, "doing")] }] });
  const { findAll } = await mount(Columns, props({ columns, board: "flux", splits: [narrow, wide] }));
  assert.deepEqual(findAll("[data-test=split-band] [data-test=split-tag]").map(text), ["Carte mère 41", "Carte mère 40"]);
  assert.deepEqual(findAll("[data-test=split-group-parent]").map(text), ["n° 41", "n° 40"]);
  assert.deepEqual(findAll("[data-test=split-group]").map((g) => g.getAttribute("data-tone")), ["family", "family-2"]);
});

test("a card shows the agent its activity names, as the page gives it, and a click on it emits the agent", async () => {
  const columns: CardColumn[] = [{ id: "todo", label: "À faire", count: 2, groups: [], states: [{ state: "todo", label: "À faire", start: false, fold: false, grouped: 0, end: "", total: 0, cards: [
    placed(1, "todo", [], [], { handler: "id-1", handler_name: "card-1", handler_agent: "ravel", active: 1 }), placed(2, "todo", [], [], { handler: "id-2", handler_name: "card-2", handler_agent: "satie" }),
  ] }] }];
  const agents = { ravel: { id: "ravel", name: "Ravel", has_face: false, state: "au travail", presence: "working" as const } };
  const { findAll, emitted } = await mount(Columns, props({ columns, agents }));
  const [one, two] = findAll("[data-test=board-card]");
  assert.equal(text(one!.querySelector("[data-test=board-card-agent] b")), "Ravel");
  assert.equal(two!.querySelector("[data-test=board-card-agent]"), null);   // an agent the page does not know is not drawn
  (one!.querySelector("[data-test=board-card-agent]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.agent, [["ravel"]]);
});

test("an agent at work is at work on the cards it runs on, and silent on the others", async () => {
  const columns: CardColumn[] = [{ id: "todo", label: "À faire", count: 2, groups: [], states: [{ state: "todo", label: "À faire", start: false, fold: false, grouped: 0, end: "", total: 0, cards: [
    placed(1, "todo", [], [], { handler: "id-1", handler_name: "card-1", handler_agent: "ravel", active: 1 }), placed(2, "todo", [], [], { handler: "id-2", handler_name: "card-2", handler_agent: "ravel" }),
  ] }] }];
  const agents = { ravel: { id: "ravel", name: "Ravel", has_face: false, state: "au travail", presence: "working" as const } };
  const { findAll } = await mount(Columns, props({ columns, agents, presence: { working: "au travail", quiet: "silencieux" } }));
  const who = findAll("[data-test=board-card-agent]");
  assert.deepEqual(who.map((w) => w.getAttribute("data-presence")), ["working", "quiet"]);
  assert.deepEqual(who.map((w) => text(w.querySelector("span:not(.persona__face)"))), ["au travail", "silencieux"]);
});

test("the agents at work on a card are faces after its handler, those off the team link to their session, and a deposit's pill leads to its tab", async () => {
  const columns: CardColumn[] = [{ id: "todo", label: "À faire", count: 1, groups: [], states: [{ state: "todo", label: "À faire", start: false, fold: false, grouped: 0, end: "", total: 0, cards: [
    placed(1, "todo", [], [], { handler: "id-1", handler_name: "card-1", handler_agent: "ravel", active: 3, deposited: [{ id: "plan", label: "Plan", count: 2 }],
      at_work: [{ agent: "satie", agent_name: "satie", session: "s-satie" }, { agent: "zz", agent_name: "Zoé", session: "s-zz" }] }),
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

test("an end state's head carries its total, an in-progress state's does not, and a column of one end state counts its total", async () => {
  const columns: CardColumn[] = [
    { id: "work", label: "Travail", count: 1, groups: [], states: [
      { state: "doing", label: "En cours", start: false, fold: false, grouped: 0, end: "", total: 1, cards: [placed(1, "doing", [])] },
      { state: "done", label: "Livré", start: false, fold: false, grouped: 0, end: "success", total: 42, cards: [placed(2, "done", [])] },
      { state: "dropped", label: "Abandonné", start: false, fold: false, grouped: 0, end: "failure", total: 0, cards: [] },
    ] },
    { id: "after", label: "Livraison", count: 42, groups: [], states: [
      { state: "shipped", label: "Livraison", start: false, fold: false, grouped: 0, end: "success", total: 42, cards: [placed(3, "shipped", [])] },
    ] },
  ];
  const { find } = await mount(Columns, props({ columns }));
  assert.equal(text(find("[data-test=board-state-total-done]")), "42");
  assert.equal(find("[data-test=board-state-total-doing]"), null);
  assert.equal(find("[data-test=board-state-total-dropped]"), null);   // an empty end state has nothing to count
  assert.equal(text(find("[data-test=board-column-after] header .num")), "42");
});

test("with stateTo, an end state's total is the link « voir les N » to its page, in the head of its column when it has one state; never on a state in progress", async () => {
  const columns: CardColumn[] = [
    { id: "work", label: "Travail", count: 1, groups: [], states: [
      { state: "doing", label: "En cours", start: false, fold: false, grouped: 0, end: "", total: 1, cards: [placed(1, "doing", [])] },
      { state: "done", label: "Livré", start: false, fold: false, grouped: 0, end: "success", total: 42, cards: [placed(2, "done", [])] },
    ] },
    { id: "after", label: "Livraison", count: 42, groups: [], states: [
      { state: "shipped", label: "Livraison", start: false, fold: false, grouped: 0, end: "success", total: 42, cards: [placed(3, "shipped", [])] },
    ] },
  ];
  const { find } = await mount(Columns, props({ columns, stateTo: (s: string) => `/boards/flux/cards?state=${s}` }));
  const inState = find("[data-test=board-state-all-done]");
  assert.equal(inState?.getAttribute("href"), "/boards/flux/cards?state=done");
  assert.match(text(inState) ?? "", /42/);
  assert.equal(find("[data-test=board-state-all-doing]"), null);
  const inColumn = find("[data-test=board-column-after] header [data-test=board-state-all-shipped]");
  assert.equal(inColumn?.getAttribute("href"), "/boards/flux/cards?state=shipped");
  assert.equal(find("[data-test=board-column-after] header .num"), null);   // the link replaces the bare number
});

/** A card of mother `parent` (0: none) at `state`. */
const child = (id: number, parent: number, state: string): PlacedCard => { const p = placed(id, state, []); p.card.parent = parent; return p; };
const SPLIT50: CardSplit = { ...SPLIT40, parent: 50, cards: [sub(51), sub(52)], total: 2 };
const mothers = (more: Partial<Parameters<typeof props>[0]> = {}) => {
  const columns = withGroups({
    todo: [{ parent: 40, here: 2, cards: [inState(40, "todo"), child(41, 40, "todo"), child(42, 40, "todo")] }],
    work: [{ parent: 50, here: 1, cards: [child(51, 50, "doing")] }],
  }, { todo: [placed(1, "todo", [])] });
  return mount(Columns, props({ columns, strays: [child(43, 40, "gone"), child(44, 0, "gone")], board: "flux", splits: [SPLIT40, SPLIT50], ...more }));
};
const foldedIds = (findAll: (s: string) => Element[]) => findAll("[data-test=board-card]").filter((c) => c.hasAttribute("data-folded")).map((c) => text(c.querySelector(".cardtile__title"))!.replace("Carte ", ""));

test("a mother's order folds each of her sub-cards, in a halo and among the cards of an unknown state, and nothing else of the band, halo or meta tile", async () => {
  const open = await mothers();
  const shut = await mothers({ folds: F({ splits: { 40: true } }) });
  assert.deepEqual(foldedIds(shut.findAll), ["41", "42", "43"]);
  assert.deepEqual(foldedIds(open.findAll), []);
  const same = (s: string, a: Element | null, b: Element | null) => assert.equal(a!.outerHTML.replace(/ data-folded=""/g, ""), b!.outerHTML.replace(/ data-folded=""/g, ""), s);
  same("bar", open.find("[data-test=split-band] .splitband__progress"), shut.find("[data-test=split-band] .splitband__progress"));
  same("halo head", open.find("[data-test=split-here]"), shut.find("[data-test=split-here]"));
  same("meta", open.find("[data-meta]"), shut.find("[data-meta]"));
  assert.equal(shut.find("[data-test=split-count]")!.textContent, open.find("[data-test=split-count]")!.textContent);
});

test("a mother's unfolded order opens her sub-cards of a state folded by default", async () => {
  const columns = withGroups({ work: [{ parent: 40, here: 1, cards: [child(41, 40, "doing")] }] });
  const folded = (more = {}) => mount(Columns, props({ columns: columns.map((c) => ({ ...c, states: c.states.map((s) => ({ ...s, fold: true })) })), board: "flux", splits: [SPLIT40], ...more }));
  assert.deepEqual(foldedIds((await folded()).findAll), ["41"]);
  assert.deepEqual(foldedIds((await folded({ folds: F({ splits: { 40: false } }) })).findAll), []);
});

test("a gesture on one sub-card opens only it, and the mother's button keeps her order", async () => {
  const { find, findAll } = await mothers({ folds: F({ splits: { 40: true }, cards: { 41: false } }) });
  assert.deepEqual(foldedIds(findAll), ["42", "43"]);
  assert.equal(find("[data-test=split-fold]")!.getAttribute("aria-expanded"), "false");
});

test("another mother and a card with none do not move", async () => {
  const { findAll } = await mothers({ folds: F({ splits: { 40: true } }) });
  assert.equal(foldedIds(findAll).some((id) => ["1", "44", "51"].includes(id)), false);
});

test("with the board dense the button offers to unfold, and a click tells the page the opposite of what it shows", async () => {
  const { findAll, emitted } = await mothers({ folds: F({ dense: true }) });
  const button = findAll("[data-test=split-fold]")[0] as HTMLButtonElement;
  assert.equal(button.getAttribute("aria-label"), "Déplier les sous-cartes de la carte mère 40");
  button.click();
  assert.deepEqual(emitted.foldSplit, [[40, false]]);
  const shut = await mothers({ folds: F({ splits: { 40: false }, dense: true }) });
  assert.equal((shut.findAll("[data-test=split-fold]")[0] as HTMLButtonElement).getAttribute("aria-expanded"), "true");
});
