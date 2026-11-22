import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, nuxt, settle, startEach } from "../../../../test/composable.ts";
import { detail } from "../../test/fixtures.ts";
import { useCardDecidePanel } from "./useCardDecidePanel.ts";

startEach(import.meta.url);

/** A card the brick lists as waiting for the Director on a board (`word`: `awaits` a verdict, `asks` an answer). */
const waiting = (id: number, word = "awaits", board = "self", since = `2026-11-09T10:0${id}:00Z`) => ({ card: { id, title: `Carte ${id}`, board }, word, since, late: false });
const lists = (...cards: ReturnType<typeof waiting>[]) => gateway.on("GET /api/cards/awaiting", { cards });
const OK = { decision: "validation", option: "ok", note: "" };

test("the panel is closed until the address asks for a card (?decide=), and reads nothing then", async () => {
  lists(waiting(1));
  const { result, unmount } = await mountComposable(() => useCardDecidePanel());
  assert.equal(result.open.value, false);
  assert.equal(gateway.calls.filter((c) => c.path.startsWith("/api/cards/") && c.path !== "/api/cards/awaiting").length, 0);
  await unmount();
});

test("the card asked for in the address is the one shown, with the verdict it awaits", async () => {
  gateway.on("GET /api/cards/1", detail());
  lists(waiting(1), waiting(2));
  nuxt.route.query = { decide: "1" };
  const { result, unmount } = await mountComposable(() => useCardDecidePanel());
  assert.equal(result.open.value, true);
  assert.equal(result.detail.value?.card.id, 1);
  assert.deepEqual(result.awaited.value.map((x) => x.id), ["validation"]);
  await unmount();
});

test("the next card is the first of the open card's board that awaits a verdict, the longest wait first, the open one left out", async () => {
  gateway.on("GET /api/cards/3", detail());
  lists(waiting(9, "awaits", "autre"), waiting(5, "asks"), waiting(3), waiting(7), waiting(8));
  nuxt.route.query = { decide: "3" };
  const { result, unmount } = await mountComposable(() => useCardDecidePanel());
  assert.equal(result.next.value?.card.id, 7);   // not 9 (another board), not 5 (an answer is given on the card's page), not 3 (this one)
  assert.equal(result.remaining.value, 2);
  await unmount();
});

test("a verdict is sent and the card read again; the panel stays on it, and offers the next card as a button", async () => {
  gateway.on("GET /api/cards/1", detail());
  gateway.on("GET /api/cards/2", detail({ card: { ...detail().card, id: 2, title: "Carte 2" } }));
  gateway.on("POST /api/cards/1/decisions", { taken: {}, told: "" });
  lists(waiting(1), waiting(2));
  nuxt.route.query = { decide: "1" };
  const { result, unmount } = await mountComposable(() => useCardDecidePanel());
  await result.decide(OK);
  await settle();
  assert.deepEqual(gateway.to("POST /api/cards/1/decisions").map((c) => c.body), [OK]);
  assert.equal(nuxt.route.query.decide, "1");   // it does not jump by itself
  assert.equal(result.next.value?.card.id, 2);
  assert.deepEqual(nuxt.toasts, []);
  result.skip();
  await settle();
  assert.equal(nuxt.route.query.decide, "2");   // the button does
  await unmount();
});

test("with no card left, the panel closes and a toast says nothing is left to decide on the board", async () => {
  gateway.on("GET /api/cards/1", detail());
  gateway.on("POST /api/cards/1/decisions", { taken: {}, told: "" });
  lists(waiting(1));
  nuxt.route.query = { decide: "1" };
  const { result, unmount } = await mountComposable(() => useCardDecidePanel());
  lists();   // once decided, it no longer awaits
  await result.decide(OK);
  await settle();
  assert.equal(result.open.value, false);
  assert.equal(nuxt.route.query.decide, undefined);
  assert.deepEqual(nuxt.toasts.map((t) => t.title), ["Plus rien à trancher sur ce board."]);
  await unmount();
});

test("a verdict the core refuses stays on the card, and says why", async () => {
  gateway.on("GET /api/cards/1", detail());
  gateway.on("POST /api/cards/1/decisions", () => { throw gateway.failure(409, "le verdict est déjà pris"); });
  lists(waiting(1), waiting(2));
  nuxt.route.query = { decide: "1" };
  const { result, unmount } = await mountComposable(() => useCardDecidePanel());
  await result.decide(OK);
  await settle();
  assert.equal(result.deciding.failure.value, "le verdict est déjà pris");
  assert.equal(nuxt.route.query.decide, "1");
  await unmount();
});

test("« Carte suivante » shows the next one without deciding; a card opened is not offered again as its own next", async () => {
  gateway.on("GET /api/cards/1", detail());
  gateway.on("GET /api/cards/2", detail({ card: { ...detail().card, id: 2 } }));
  lists(waiting(1), waiting(2));
  nuxt.route.query = { decide: "1" };
  const { result, unmount } = await mountComposable(() => useCardDecidePanel());
  result.skip();
  await settle();
  assert.equal(nuxt.route.query.decide, "2");
  assert.equal(result.next.value?.card.id, 1);
  await unmount();
});

test("closing the panel takes ?decide= off the address and keeps the rest of it", async () => {
  gateway.on("GET /api/cards/1", detail());
  lists(waiting(1));
  nuxt.route.query = { decide: "1", q: "tri" };
  const { result, unmount } = await mountComposable(() => useCardDecidePanel());
  result.open.value = false;
  assert.deepEqual({ ...nuxt.route.query }, { q: "tri" });
  await unmount();
});

test("a pill or a tile opens the panel on a card: show(id) writes it in the address, ", async () => {
  gateway.on("GET /api/cards/4", detail());
  lists(waiting(4));
  const { result, unmount } = await mountComposable(() => useCardDecidePanel());
  result.show(4);
  assert.equal(nuxt.route.query.decide, "4");
  assert.deepEqual(nuxt.toasts, []);
  await unmount();
});

test("the pieces of the verdict are read as text, once, while the panel shows the card", async () => {
  const piece = { ...detail().awaited[0]!.deposits[0]!, id: 5, type: "framing", name: "cadrage.md" };
  gateway.on("GET /api/cards/1", detail({ awaited: [{ ...detail().awaited[0]!, deposits: [piece] }] }));
  gateway.on("GET /api/cards/1/artifacts/5", "# Le cadrage");
  lists(waiting(1));
  nuxt.route.query = { decide: "1" };
  const { result, unmount } = await mountComposable(() => useCardDecidePanel());
  await settle();
  assert.deepEqual(result.pieces.value.map((d) => d.id), [5]);
  assert.equal(result.texts.value[5], "# Le cadrage");
  await unmount();
});

test("once the verdict is taken, the pieces it was taken on stay in view: the card awaits nothing more, the panel is not blank", async () => {
  gateway.on("GET /api/cards/1", detail());
  gateway.on("POST /api/cards/1/decisions", { taken: {}, told: "" });
  lists(waiting(1), waiting(2));
  nuxt.route.query = { decide: "1" };
  const { result, unmount } = await mountComposable(() => useCardDecidePanel());
  const before = result.pieces.value.map((p) => p.id);
  assert.ok(before.length);
  gateway.on("GET /api/cards/1", detail({ awaited: [] }));
  await result.decide(OK);
  await settle();
  assert.deepEqual(result.awaited.value, []);
  assert.deepEqual(result.pieces.value.map((p) => p.id), before);
  await unmount();
});
