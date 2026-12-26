import { test } from "node:test";
import assert from "node:assert/strict";
import { ref, watch } from "vue";
import { gateway, ledOnceGone, mountComposable, nuxt, settle, startEach, tick } from "../../../../test/composable.ts";
import { useBoard } from "./useBoard.ts";
import { useBoardStats } from "./useBoardStats.ts";

startEach(import.meta.url);

const cards = (capacity: number, paused = false) => ({ board: "b1", columns: [], strays: [], splits: [{ parent: 7, title: "Mère", cards: [], done: 0, total: 2, waiting: 0, columns: [] }], total: 0, open: 0, turns: { capacity, active: [1], queue: [2], paused } });
const wait = (card: number, reason = "start") => ({ card, title: "T", reason, rank: 0, since: "", late: false, director: "", director_name: "", for_reader: true });
const owes = (id: number, word: string) => ({ card: { id, board: "b1", title: `Carte ${id}` }, word, since: "2026-11-19T10:00:00Z", late: false, why: "" });
const serve = (capacity = 1, due: ReturnType<typeof owes>[] = []) => {
  gateway.on("GET /api/boards/b1", { board: { id: "b1" }, definition: "" });
  gateway.on("GET /api/boards", { boards: [], total: 0, unloaded: [], pending: [] });
  gateway.on("GET /api/cards/board/b1", cards(capacity));
  gateway.on("GET /api/cards/board/b1/waiting", { board: "b1", cards: [] as ReturnType<typeof wait>[], paused: false });
  gateway.on("GET /api/cards/awaiting", { cards: due, boards: {} });
  gateway.on("GET /api/cards/board/b1/stats", { board: "b1", running: 0 });
};
const open = (capacity = 1, due: ReturnType<typeof owes>[] = []) => { serve(capacity, due); return mountComposable(() => useBoard(ref("b1"))); };

const figures = () => gateway.to("GET /api/cards/board/b1/stats").length;
test("the figures of a section nobody saw are asked for once, after all the page reads: it finds them as it opens", async () => {
  let answer!: (v: unknown) => void;
  serve();
  gateway.on("GET /api/cards/board/b1/waiting", () => new Promise((ok) => { answer = ok; }));
  const { result, unmount } = await mountComposable(() => useBoard(ref("b1")));
  assert.equal(figures(), 0, "one of the page's reads still goes");
  answer({ board: "b1", cards: [], paused: false });
  await result.whole;
  await settle();
  assert.deepEqual([figures(), nuxt.data.get("board-stats-b1")?.data.value], [1, { board: "b1", running: 0 }]);
  serve();
  await result.refresh();
  assert.equal(figures(), 1);
  await unmount();
});

test("the figures are asked for neither once the page is left nor for a board whose definition cannot be read", async () => {
  let answer!: (v: unknown) => void;
  serve();
  gateway.on("GET /api/cards/board/b1/waiting", () => new Promise((ok) => { answer = ok; }));
  const { unmount } = await mountComposable(() => useBoard(ref("b1")));
  await unmount();
  answer({ board: "b1", cards: [], paused: false });
  await settle();
  serve();
  gateway.on("GET /api/boards/b1", { board: { id: "b1", problem: "illisible", routines: [] }, definition: "" });
  const broken = await mountComposable(() => useBoard(ref("b1")));
  await broken.result.whole;
  await settle();
  assert.equal(figures(), 0);
  await broken.unmount();
});

test("638:C3 the page is whole once the figures, asked after its reads, have answered too", async () => {
  let answer!: (v: unknown) => void;
  gateway.on("GET /api/boards/b1", { board: { id: "b1" }, definition: "" });
  gateway.on("GET /api/boards", { boards: [], total: 0, unloaded: [], pending: [] });
  gateway.on("GET /api/cards/board/b1", cards(1));
  gateway.on("GET /api/cards/board/b1/waiting", { board: "b1", cards: [], paused: false });
  gateway.on("GET /api/cards/awaiting", { cards: [], boards: {} });
  gateway.on("GET /api/cards/board/b1/stats", () => new Promise((ok) => { answer = ok; }));
  const { result, unmount } = await mountComposable(() => { const b = useBoard(ref("b1")); b.asked(useBoardStats(() => "b1").ready); return b; });
  let whole = false;
  void result.whole.then(() => { whole = true; });
  await settle();
  assert.equal(whole, false);
  answer({ board: "b1", running: 0 });
  await settle();
  assert.equal(whole, true);
  await unmount();
});

test("a board with a watch reads nothing of its stewards: what watches it is the Veille's read", async () => {
  gateway.on("GET /api/boards/b1/stewards", { board: "b1", stewards: [], at_work: [] });
  const { result, unmount } = await open();
  gateway.on("GET /api/boards/b1", { board: { id: "b1", watch: { steward: "watcher" }, routines: [] }, definition: "" });
  await result.refresh();
  await tick(16_000);
  assert.ok(result.data.value?.board.watch);
  assert.equal(gateway.to("GET /api/boards/b1/stewards").length, 0);
  await unmount();
});

test("the cards are said read once they answered, not before: the page is drawn before its reads", async () => {
  let answer!: (v: unknown) => void;
  gateway.on("GET /api/boards/b1", { board: { id: "b1" }, definition: "" });
  gateway.on("GET /api/boards", { boards: [], total: 0, unloaded: [], pending: [] });
  gateway.on("GET /api/cards/board/b1/waiting", { board: "b1", cards: [], paused: false });
  gateway.on("GET /api/cards/board/b1/stats", { board: "b1", running: 0 });
  gateway.on("GET /api/cards/awaiting", { cards: [], boards: {} });
  gateway.on("GET /api/cards/board/b1", () => new Promise((ok) => { answer = ok; }));
  const { result, unmount } = await mountComposable(() => useBoard(ref("b1")));
  assert.equal(result.cardsRead.value, false);
  answer(cards(1));
  await settle();
  assert.equal(result.cardsRead.value, true);
  await unmount();
});

test("the splits the board draws are read with its cards", async () => {
  const { result, unmount } = await open();
  assert.deepEqual(result.splits.value.map((s) => s.parent), [7]);
  await unmount();
});

test("the issues are read without fresh when the dialog opens, and with fresh=1 on « Relire »", async () => {
  gateway.on("GET /api/cards/board/b1/issues", { board: "b1", issues: [] });
  const { result, unmount } = await open();
  result.armOpen.value = true;
  await settle();
  assert.deepEqual(gateway.to("GET /api/cards/board/b1/issues")[0]?.query, { group: "", fresh: undefined });
  await result.readIssues(true);
  assert.deepEqual(gateway.to("GET /api/cards/board/b1/issues")[1]?.query, { group: "", fresh: 1 });
  await unmount();
});

test("the capacity is set to the value asked and the board read again follows it", async () => {
  const { result, unmount } = await open();
  assert.equal(result.turns.value.capacity, 1);
  gateway.on("PUT /api/boards/b1/capacity", { board: "b1", capacity: 2 });
  gateway.on("GET /api/cards/board/b1", cards(2));
  await result.setCapacity(2);
  assert.deepEqual(gateway.to("PUT /api/boards/b1/capacity")[0]?.body, { value: 2 });
  assert.equal(result.turns.value.capacity, 2);
  await unmount();
});

test("the board is paused or resumed with no state, and the board read again follows it", async () => {
  const { result, unmount } = await open(3);
  assert.equal(result.turns.value.paused, false);
  gateway.on("PUT /api/boards/b1/pause", { board: "b1", state: "", paused: true });
  gateway.on("GET /api/cards/board/b1", cards(3, true));
  const lists = gateway.to("GET /api/boards").length;
  await result.setBoardPause(true);
  assert.ok(gateway.to("GET /api/boards").length > lists);
  assert.deepEqual(gateway.to("PUT /api/boards/b1/pause")[0]?.body, { state: "", paused: true });
  assert.deepEqual([result.turns.value.paused, result.turns.value.capacity], [true, 3]);
  gateway.on("PUT /api/boards/b1/pause", { board: "b1", state: "", paused: false });
  gateway.on("GET /api/cards/board/b1", cards(3));
  await result.setBoardPause(false);
  assert.equal(result.turns.value.paused, false);
  await unmount();
});

test("a refused capacity is said and the board stays as it was", async () => {
  const { result, unmount } = await open();
  gateway.on("PUT /api/boards/b1/capacity", () => { throw gateway.failure(422, "capacité invalide"); });
  await result.setCapacity(100);
  assert.match(result.capacitating.failure.value, /capacité invalide/);
  assert.equal(result.turns.value.capacity, 1);
  await unmount();
});

test("a state's capacity is set with its state, and the lines of the board read again follow it", async () => {
  const { result, unmount } = await open();
  assert.deepEqual(result.stateLines.value, {});
  gateway.on("PUT /api/boards/b1/capacity", { board: "b1", capacity: 1, state: "landing" });
  gateway.on("GET /api/cards/board/b1", { ...cards(1), state_lines: { landing: { capacity: 1, placed: [1], queue: [2], paused: false } } });
  await result.setStateCapacity("landing", 1);
  assert.deepEqual(gateway.to("PUT /api/boards/b1/capacity")[0]?.body, { value: 1, state: "landing" });
  assert.deepEqual(result.stateLines.value.landing?.queue, [2]);
  await unmount();
});

test("a state is paused or resumed by its name and the lines of the board read again follow it", async () => {
  const { result, unmount } = await open();
  gateway.on("PUT /api/boards/b1/pause", { board: "b1", state: "landing", paused: true });
  gateway.on("GET /api/cards/board/b1", { ...cards(1), state_lines: { landing: { capacity: 0, placed: [], queue: [2], paused: true } } });
  await result.setStatePause("landing", true);
  assert.deepEqual(gateway.to("PUT /api/boards/b1/pause")[0]?.body, { state: "landing", paused: true });
  assert.equal(result.stateLines.value.landing?.paused, true);
  gateway.on("PUT /api/boards/b1/pause", () => { throw gateway.failure(422, "état inconnu"); });
  await result.setStatePause("nulle", true);
  assert.match(result.capacitating.failure.value, /état inconnu/);
  await unmount();
});

test("a preset is applied by its name, and the cards and the boards' list read again follow it", async () => {
  const { result, unmount } = await open();
  gateway.on("PUT /api/boards/b1/preset", { id: "b1" });
  gateway.on("GET /api/cards/board/b1", cards(0, false));
  const lists = gateway.to("GET /api/boards").length;
  await result.applyPreset("construction");
  assert.deepEqual(gateway.to("PUT /api/boards/b1/preset")[0]?.body, { name: "construction" });
  assert.ok(gateway.to("GET /api/boards").length > lists);
  assert.equal(result.turns.value.capacity, 0);
  gateway.on("PUT /api/boards/b1/preset", () => { throw gateway.failure(404, "preset inconnu"); });
  await result.applyPreset("nul");
  assert.match(result.capacitating.failure.value, /preset inconnu/);
  await unmount();
});

const routine = { routine: { id: "hygiene", label: "Hygiène", every: 30, title: "T", type: "", brief: "", quota: "", places: 0, empty: false }, on: true, card: 0, last_at: "", next_at: "", held: "", why: "" };
const routined = async () => {
  gateway.on("GET /api/boards/b1", { board: { id: "b1", routines: [routine.routine] }, definition: "" });
  gateway.on("GET /api/cards/board/b1", cards(1));
  gateway.on("GET /api/boards/b1/routines", { board: "b1", routines: [routine] });
  return mountComposable(() => useBoard(ref("b1")));
};

test("a board that declares routines reads them apart from its cards, and one that declares none reads none", async () => {
  const { result, unmount } = await routined();
  assert.deepEqual(result.routines.value.map((r) => r.routine.id), ["hygiene"]);
  await unmount();
  gateway.on("GET /api/boards/b2", { board: { id: "b2", routines: [] }, definition: "" });
  gateway.on("GET /api/cards/board/b2", { ...cards(0), board: "b2" });
  const none = await mountComposable(() => useBoard(ref("b2")));
  assert.deepEqual(none.result.routines.value, []);
  assert.equal(gateway.to("GET /api/boards/b2/routines").length, 0);
  await none.unmount();
});

test("a routine run now opens its card and the board and its routines are read again", async () => {
  const { result, unmount } = await routined();
  gateway.on("POST /api/boards/b1/routines/hygiene/run", { id: 7, routine: "hygiene" });
  gateway.on("GET /api/boards/b1/routines", { board: "b1", routines: [{ ...routine, card: 7, held: "running" }] });
  await result.runRoutine("hygiene");
  assert.equal(gateway.to("POST /api/boards/b1/routines/hygiene/run").length, 1);
  assert.equal(result.routines.value[0]?.card, 7);
  await unmount();
});

test("a routine is switched off with its answer, and a refusal is said", async () => {
  const { result, unmount } = await routined();
  gateway.on("PUT /api/boards/b1/routines/hygiene", { ...routine, on: false, held: "off" });
  gateway.on("GET /api/boards/b1/routines", { board: "b1", routines: [{ ...routine, on: false, held: "off" }] });
  await result.switchRoutine("hygiene", false);
  assert.deepEqual(gateway.to("PUT /api/boards/b1/routines/hygiene")[0]?.body, { on: false });
  assert.equal(result.routines.value[0]?.on, false);
  gateway.on("PUT /api/boards/b1/routines/hygiene", () => { throw gateway.failure(404, "pas de routine" ); });
  await result.switchRoutine("hygiene", true);
  assert.match(result.routining.failure.value, /pas de routine/);
  await unmount();
});

test("a text searched reads the board's cards again with it, and an empty one asks for no filter", async () => {
  gateway.on("GET /api/boards/b1", { board: { id: "b1" }, definition: "" });
  gateway.on("GET /api/cards/board/b1", cards(0));
  const search = ref("");
  const { result, unmount } = await mountComposable(() => useBoard(ref("b1"), search));
  assert.deepEqual(gateway.to("GET /api/cards/board/b1").at(-1)?.query ?? {}, {});
  gateway.on("GET /api/cards/board/b1", { ...cards(0), total: 1 });
  search.value = "tableau";
  await settle();
  assert.deepEqual(gateway.to("GET /api/cards/board/b1").at(-1)?.query, { query: "tableau" });
  assert.equal(result.count.value, 1);
  await unmount();
});

test("what waits is read apart from the cards: the search narrows the cards, never what waits for the Director, and a refresh reads it again", async () => {
  const { result, unmount } = await open();
  assert.deepEqual([result.waiting.value.read, result.waiting.value.count], ["ok", 0]);
  gateway.on("GET /api/cards/board/b1/waiting", { board: "b1", cards: [wait(1, "asks"), wait(2, "awaits"), wait(3), wait(4)], paused: false });
  await result.refresh();
  assert.deepEqual(result.waiting.value.yours.flatMap((g) => g.cards.map((c) => c.card)), [1, 2]);
  assert.deepEqual(result.waiting.value.held.flatMap((g) => g.cards.map((c) => c.card)), [3, 4]);
  assert.equal(gateway.to("GET /api/cards/board/b1/waiting").at(-1)?.query, undefined);
  gateway.on("GET /api/cards/board/b1", cards(1));
  await result.refresh();
  assert.equal(result.waiting.value.count, 2);
  await unmount();
});

test("a card the brick no longer lists leaves the fold at the next read", async () => {
  gateway.on("GET /api/cards/board/b1/waiting", { board: "b1", cards: [wait(1, "asks")], paused: false });
  const { result, unmount } = await open();
  gateway.on("GET /api/cards/board/b1/waiting", { board: "b1", cards: [wait(1, "asks")], paused: false });
  await result.refresh();
  assert.equal(result.waiting.value.count, 1);
  gateway.on("GET /api/cards/board/b1/waiting", { board: "b1", cards: [], paused: false });
  await result.refresh();
  assert.deepEqual([result.waiting.value.count, result.waiting.value.read], [0, "ok"]);
  await unmount();
});

test("a read of what waits that fails says so: it is never what nothing waits", async () => {
  const { result, unmount } = await open();
  gateway.on("GET /api/cards/board/b1/waiting", () => { throw gateway.failure(500, "boom"); });
  await result.refresh().catch(() => undefined);
  await settle();
  assert.equal(result.waiting.value.read, "failed");
  await unmount();
});

test("what waits for the Director is the brick's for the board, whatever is searched or filtered: its tally, the cards ringed, the longest verdict", async () => {
  const { result, unmount } = await open();
  assert.equal(result.toDecide.value?.total, undefined);
  assert.equal(result.longest.value?.id, undefined);
  const tally = { board: "b1", total: 3, asks: 1, awaits: 2, failed: 0, verdict: 5 };
  gateway.on("GET /api/cards/awaiting", { cards: [owes(9, "asks"), owes(5, "awaits"), owes(6, "awaits")], boards: { b1: tally } });
  await result.refresh();
  assert.deepEqual(result.toDecide.value, tally);
  assert.deepEqual(result.awaiting.value, [9, 5, 6]);
  assert.equal(result.longest.value?.id, 5);
  assert.deepEqual(gateway.to("GET /api/cards/awaiting").at(-1)?.query, { board: "b1" });
  await unmount();
});

test("the cards open are the board's, whatever is searched: the badge does not follow the search", async () => {
  gateway.on("GET /api/boards/b1", { board: { id: "b1" }, definition: "" });
  gateway.on("GET /api/cards/board/b1", { ...cards(0), total: 1, open: 4 });
  const search = ref("tableau");
  const { result, unmount } = await mountComposable(() => useBoard(ref("b1"), search));
  assert.deepEqual([result.count.value, result.openCards.value], [1, 4]);
  await unmount();
});

test("the cards of an agent are asked with the search, and read again when either changes", async () => {
  gateway.on("GET /api/boards/b1", { board: { id: "b1" }, definition: "" });
  gateway.on("GET /api/cards/board/b1", { ...cards(0), total: 2 });
  const [search, agent] = [ref(""), ref("")];
  const { result, unmount } = await mountComposable(() => useBoard(ref("b1"), search, agent));
  assert.equal(gateway.to("GET /api/cards/board/b1").at(-1)?.query?.agent, undefined);
  agent.value = "farrenc";
  await settle();
  assert.deepEqual(gateway.to("GET /api/cards/board/b1").at(-1)?.query, { agent: "farrenc" });
  search.value = "garde";
  await settle();
  assert.deepEqual(gateway.to("GET /api/cards/board/b1").at(-1)?.query, { query: "garde", agent: "farrenc" });
  assert.equal(result.count.value, 2);
  await unmount();
});

test("the look form opens on the board's words and sends them; the board and the sidebar's list are read again", async () => {
  gateway.on("GET /api/boards/b1", { board: { id: "b1", name: "Flux", description: "Dit.", icon: "kanban", color: "" }, definition: "" });
  gateway.on("GET /api/cards/board/b1", cards(0));
  gateway.on("PATCH /api/boards/b1", { id: "b1" });
  const { result, unmount } = await mountComposable(() => useBoard(ref("b1")));
  result.editLook();
  assert.deepEqual([result.looking.value, result.look.value], [true, { name: "Flux", description: "Dit.", icon: "kanban", color: "" }]);
  result.look.value = { ...result.look.value, name: " Autre ", color: "blue" };
  const listed = gateway.to("GET /api/boards").length;
  assert.equal(await result.describe(), true);
  assert.deepEqual(gateway.to("PATCH /api/boards/b1")[0]!.body, { name: "Autre", description: "Dit.", icon: "kanban", color: "blue" });
  assert.equal(result.looking.value, false);
  assert.equal(gateway.to("GET /api/boards").length > listed, true);
  await unmount();
});

test("a refused look stays open and says why", async () => {
  gateway.on("GET /api/boards/b1", { board: { id: "b1", name: "Flux", description: "", icon: "kanban", color: "" }, definition: "" });
  gateway.on("GET /api/cards/board/b1", cards(0));
  gateway.on("PATCH /api/boards/b1", () => { throw gateway.failure(422, "une icône inconnue"); });
  const { result, unmount } = await mountComposable(() => useBoard(ref("b1")));
  result.editLook();
  assert.equal(await result.describe(), false);
  assert.deepEqual([result.looking.value, result.describing.failure.value], [true, "une icône inconnue"]);
  await unmount();
});

test("532 the cards pinned are those of the first answer: a card that becomes due is counted by the pills, not pinned", async () => {
  const { result, unmount } = await open(1, [owes(9, "asks")]);
  await result.ready;
  assert.deepEqual(result.pinned.value, [9]);
  gateway.on("GET /api/cards/awaiting", { cards: [owes(9, "asks"), owes(5, "awaits")], boards: {} });
  await result.refresh();
  assert.deepEqual(result.awaiting.value, [9, 5]);
  assert.deepEqual(result.pinned.value, [9]);
  await unmount();
});

test("532 a board drawn on an answer of before pins what its own read says, once, however late it comes", async () => {
  nuxt.kept = true;
  const seen = await open(1, [owes(9, "asks")]);
  await seen.unmount();
  let answer!: (read: unknown) => void;
  gateway.on("GET /api/cards/awaiting", () => new Promise((ok) => { answer = ok; }));
  const { result, unmount } = await mountComposable(() => useBoard(ref("b1")));
  assert.deepEqual(result.pinned.value, [9], "what is drawn meanwhile");
  answer({ cards: [owes(5, "awaits")], boards: {} });
  await settle();
  assert.deepEqual(result.pinned.value, [5]);
  gateway.on("GET /api/cards/awaiting", { cards: [owes(9, "asks"), owes(5, "awaits")], boards: {} });
  await result.refresh();
  assert.deepEqual([result.awaiting.value, result.pinned.value], [[9, 5], [5]]);
  await unmount();
});

test("532 the tiles hold still once the board is drawn on what this visit read, not before", async () => {
  nuxt.kept = true;
  const seen = await open(1, []);
  await seen.unmount();
  let answer!: (read: unknown) => void;
  gateway.on("GET /api/cards/board/b1", () => new Promise((ok) => { answer = ok; }));
  let atAnswer: boolean | undefined;
  const { result, unmount } = await mountComposable(() => { const b = useBoard(ref("b1")); watch(() => b.turns.value.capacity, () => { atAnswer = b.steady.value; }, { flush: "post" }); return b; });
  await settle();
  assert.deepEqual([result.cardsRead.value, result.steady.value], [true, false], "drawn on what the tab kept");
  answer(cards(2));
  await settle();
  assert.deepEqual([atAnswer, result.steady.value], [false, true], "the tiles took what it says first");
  await unmount();
});

test("532 a first read that failed pins nothing: the first that answers does", async () => {
  serve();
  gateway.on("GET /api/cards/awaiting", () => { throw gateway.failure(503, "arrêtée"); });
  const { result, unmount } = await mountComposable(() => useBoard(ref("b1")));
  assert.deepEqual(result.pinned.value, []);
  gateway.on("GET /api/cards/awaiting", { cards: [owes(9, "asks")], boards: {} });
  await result.refresh();
  assert.deepEqual(result.pinned.value, [9]);
  gateway.on("GET /api/cards/awaiting", { cards: [owes(5, "awaits")], boards: {} });
  await result.refresh();
  assert.deepEqual(result.pinned.value, [9]);
  await unmount();
});

test("532 another board pins again", async () => {
  gateway.on("GET /api/boards/b2", { board: { id: "b2" }, definition: "" });
  gateway.on("GET /api/cards/board/b2", cards(1));
  gateway.on("GET /api/cards/board/b2/waiting", { board: "b2", cards: [], paused: false });
  gateway.on("GET /api/cards/board/b2/stats", { board: "b2", running: 0 });
  const id = ref("b1");
  gateway.on("GET /api/cards/awaiting", { cards: [owes(9, "asks")], boards: {} });
  gateway.on("GET /api/boards/b1", { board: { id: "b1" }, definition: "" });
  gateway.on("GET /api/boards", { boards: [], total: 0, unloaded: [], pending: [] });
  gateway.on("GET /api/cards/board/b1", cards(1));
  gateway.on("GET /api/cards/board/b1/waiting", { board: "b1", cards: [], paused: false });
  gateway.on("GET /api/cards/board/b1/stats", { board: "b1", running: 0 });
  const { result, unmount } = await mountComposable(() => useBoard(id));
  await result.ready;
  assert.deepEqual(result.pinned.value, [9]);
  gateway.on("GET /api/cards/awaiting", { cards: [owes(4, "awaits")], boards: {} });
  id.value = "b2";
  await settle();
  assert.deepEqual(result.pinned.value, [4]);
  await unmount();
});

test("532 an empty first answer pins nothing, and what comes later stays out", async () => {
  const { result, unmount } = await open();
  await result.ready;
  assert.deepEqual(result.pinned.value, []);
  gateway.on("GET /api/cards/awaiting", { cards: [owes(5, "awaits")], boards: {} });
  await result.refresh();
  assert.deepEqual(result.pinned.value, []);
  await unmount();
});

test("584:C4 the cards of a lot are asked with it, and read again when it changes", async () => {
  gateway.on("GET /api/boards/b1", { board: { id: "b1" }, definition: "" });
  gateway.on("GET /api/cards/board/b1", cards(0));
  const lot = ref("");
  const { unmount } = await mountComposable(() => useBoard(ref("b1"), ref(""), ref(""), lot));
  assert.equal(gateway.to("GET /api/cards/board/b1").at(-1)?.query?.lot, undefined);
  lot.value = "1.9.0";
  await settle();
  assert.deepEqual(gateway.to("GET /api/cards/board/b1").at(-1)?.query, { lot: "1.9.0" });
  await unmount();
});

test("657:C5 the cards are sought under a search or a lot, not under an agent or blanks", async () => {
  gateway.on("GET /api/boards/b1", { board: { id: "b1" }, definition: "" });
  gateway.on("GET /api/cards/board/b1", { ...cards(0), open_by_lot: { "1.9.0": 2 } });
  const [search, agent, lot] = [ref(""), ref(""), ref("")];
  const { result, unmount } = await mountComposable(() => useBoard(ref("b1"), search, agent, lot));
  const under = async (s: string, a: string, l: string) => { [search.value, agent.value, lot.value] = [s, a, l]; await settle(); return result.sought.value; };
  assert.deepEqual(result.openByLot.value, { "1.9.0": 2 });
  assert.equal(result.sought.value, false);
  assert.equal(await under("garde", "", ""), true);
  assert.equal(await under("  ", "farrenc", ""), false);
  assert.equal(await under("", "", "1.9.0"), true);
  await unmount();
});

test("657:C4 `sought` keeps its value until the answer asked under the new filter has arrived", async () => {
  gateway.on("GET /api/boards/b1", { board: { id: "b1" }, definition: "" });
  gateway.on("GET /api/cards/board/b1", cards(0));
  const search = ref("");
  const { result, unmount } = await mountComposable(() => useBoard(ref("b1"), search));
  let answer!: (v: unknown) => void;
  gateway.on("GET /api/cards/board/b1", () => new Promise((ok) => { answer = ok; }));
  search.value = "garde";
  await settle();
  assert.equal(result.sought.value, false);
  answer(cards(0));
  await settle();
  assert.equal(result.sought.value, true);
  await unmount();
});

test("a type asked of the steward leads to their session who stayed on the board, not who left it meanwhile", async () => {
  gateway.on("POST /api/boards/b1/types", { session: "s 4" });
  const { result, unmount } = await open();
  assert.equal(await result.askType(), true);
  assert.deepEqual(nuxt.navigations.splice(0), ["/observability/sessions/s%204"]);
  assert.deepEqual(await ledOnceGone("POST /api/boards/b1/types", { session: "s 4" }, result.askType), []);
  await unmount();
});

test("584:C5 setLot puts a card in a lot (POST /cards/<n>/lot), then reads the board and its cards again; a refusal keeps its why", async () => {
  const { result, unmount } = await open();
  gateway.on("POST /api/cards/12/lot", { id: 12 });
  const reads = [gateway.to("GET /api/boards/b1").length, gateway.to("GET /api/cards/board/b1").length];
  await result.setLot(12, "1.9.0");
  assert.deepEqual(gateway.to("POST /api/cards/12/lot").map((c) => c.body), [{ to: "1.9.0" }]);
  assert.equal(gateway.to("GET /api/boards/b1").length, reads[0]! + 1);
  assert.equal(gateway.to("GET /api/cards/board/b1").length, reads[1]! + 1);
  gateway.on("POST /api/cards/12/lot", () => { throw gateway.failure(409, "le lot a atterri", "LANDED"); });
  await result.setLot(12, "1.8.0");
  assert.match(result.lotting.failure.value, /a atterri/);
  await unmount();
});
