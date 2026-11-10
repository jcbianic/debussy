import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { gateway, mountComposable, startEach, tick } from "../../../../test/composable.ts";
import type { Call } from "../../../../test/nuxt.ts";
import { useLaneCards } from "./useLaneCards.ts";

startEach(import.meta.url);

const card = (id: number) => ({ id, title: `Carte ${id}`, state: "todo", board: "flux" });
const placed = (id: number) => ({ card: card(id), activity: {}, moves: [], awaited: [], waiting: [], outcome: "" });
const on = (ids: number[]) => ({ board: "flux", total: ids.length, turns: {}, state_lines: {}, strays: [], columns: [{ id: "a", label: "A", count: ids.length, states: [{ state: "todo", label: "À faire", start: true, fold: false, cards: ids.map(placed) }] }] });
const roster = (cards: number[], told: unknown[] = []) => ({ lane: {}, cards, told });
const use = (refreshed: { n: number } = { n: 0 }) => mountComposable(() => useLaneCards(ref("1.8.0"), ref("flux"), async () => { refreshed.n++; }));

test("the cards of the lane are read in the columns of its board, and the ones it holds are told apart from the others", async () => {
  gateway.on("GET /api/lanes/1.8.0/cards", () => on([2, 1]));
  const { result, unmount } = await use();
  await tick(0);
  assert.deepEqual(result.held.value.map((c) => c.id), [2, 1]);
  assert.equal(result.columns.value.length, 1);
  await unmount();
});

test("the cards offered are those of the board it does not hold, read when the dialog opens and not before", async () => {
  gateway.on("GET /api/lanes/1.8.0/cards", () => on([2]));
  gateway.on("GET /api/cards", () => ({ cards: [card(1), card(2), card(3)], total: 3 }));
  const { result, unmount } = await use();
  await tick(0);
  assert.equal(gateway.to("GET /api/cards").length, 0);
  result.open.value = true;
  await tick(0);
  assert.deepEqual(gateway.to("GET /api/cards")[0]?.query, { board: "flux", limit: "200" });
  assert.deepEqual(result.candidates.value.map((c) => c.id), [1, 3]);
  assert.equal(result.unoffered.value, 0);
  await unmount();
});

test("when the board has more cards than the list gives, the dialog says how many it does not offer", async () => {
  gateway.on("GET /api/lanes/1.8.0/cards", () => on([]));
  gateway.on("GET /api/cards", () => ({ cards: [card(1)], total: 251 }));
  const { result, unmount } = await use();
  await tick(0);
  result.open.value = true;
  await tick(0);
  assert.equal(result.unoffered.value, 250);
  await unmount();
});

test("the cards chosen join, the dialog closes and the form empties, the lane and its cards are read again; what could not be told stays shown", async () => {
  let held = [2];
  gateway.on("GET /api/lanes/1.8.0/cards", () => on(held));
  gateway.on("GET /api/cards", () => ({ cards: [card(1), card(2), card(3)], total: 3 }));
  gateway.on("POST /api/lanes/1.8.0/join", () => { held = [2, 1, 3]; return roster(held, [{ card: 1, outcome: "queued", why: "" }, { card: 3, outcome: "", why: "pas d'orchestrateur" }]); });
  const refreshed = { n: 0 };
  const { result, unmount } = await use(refreshed);
  await tick(0);
  result.open.value = true;
  await tick(0);
  result.chosen.value = [1, 3];
  result.takeOut.value = true;
  assert.equal(await result.join(), true);
  assert.deepEqual(gateway.to("POST /api/lanes/1.8.0/join")[0]?.body, { cards: [1, 3], move: true });
  assert.deepEqual([result.open.value, result.chosen.value, result.takeOut.value], [false, [], false]);
  assert.deepEqual(result.held.value.map((c) => c.id), [2, 1, 3]);
  assert.equal(refreshed.n, 1);
  assert.deepEqual(result.notTold.value, ["carte 3 : pas d'orchestrateur"]);
  await unmount();
});

test("a card of another lane that joins without move is refused by the brick, which says where it is, and nothing changes", async () => {
  gateway.on("GET /api/lanes/1.8.0/cards", () => on([2]));
  gateway.on("GET /api/cards", () => ({ cards: [card(1)], total: 1 }));
  gateway.on("POST /api/lanes/1.8.0/join", () => { throw gateway.failure(409, "la carte 1 est déjà dans la lane 1.9.0"); });
  const { result, unmount } = await use();
  await tick(0);
  result.open.value = true;
  await tick(0);
  result.chosen.value = [1];
  assert.equal(await result.join(), false);
  assert.match(result.joining.failure.value, /lane 1\.9\.0/);
  assert.equal(result.open.value, true);
  assert.deepEqual(result.chosen.value, [1]);
  await unmount();
});

test("a card leaves; the lane and its cards are read again", async () => {
  let held = [2, 1];
  gateway.on("GET /api/lanes/1.8.0/cards", () => on(held));
  gateway.on("POST /api/lanes/1.8.0/leave", () => { held = [2]; return roster(held); });
  const refreshed = { n: 0 };
  const { result, unmount } = await use(refreshed);
  await tick(0);
  assert.equal(await result.leave(1), true);
  assert.deepEqual(gateway.to("POST /api/lanes/1.8.0/leave")[0]?.body, { cards: [1] });
  assert.deepEqual(result.held.value.map((c) => c.id), [2]);
  assert.equal(refreshed.n, 1);
  await unmount();
});

test("a card is moved or relaunched as on its board, through the cards' routes, and its refusal is shown", async () => {
  gateway.on("GET /api/lanes/1.8.0/cards", () => on([1]));
  gateway.on("POST /api/cards/1/state", (req: Call) => { if ((req.body as { to: string }).to === "ready") throw gateway.failure(409, "pas depuis todo"); return card(1); });
  gateway.on("POST /api/cards/1/relaunch", () => ({}));
  const { result, unmount } = await use();
  await tick(0);
  assert.equal(await result.moveCard(1, "doing"), true);
  assert.equal(await result.moveCard(1, "ready"), false);
  assert.match(result.moving.failure.value, /pas depuis todo/);
  assert.equal(await result.relaunch(1), true);
  assert.equal(gateway.to("POST /api/cards/1/relaunch").length, 1);
  await unmount();
});

test("a card is folded to a line, or unfolded, for as long as the page is open", async () => {
  gateway.on("GET /api/lanes/1.8.0/cards", () => on([1]));
  const { result, unmount } = await use();
  await tick(0);
  result.fold(1, true);
  assert.deepEqual(result.folds.value, { 1: true });
  result.fold(1, false);
  assert.deepEqual(result.folds.value, { 1: false });
  await unmount();
});
