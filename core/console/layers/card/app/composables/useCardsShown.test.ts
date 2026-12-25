import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, nuxt, settle, startEach } from "../../../../test/composable.ts";
import { useCardsShown } from "./useCardsShown.ts";

startEach(import.meta.url);

const card = (id: number) => ({ id, title: `Carte ${id}`, state: "build", board: "k7", board_name: "Flux", created_at: "2026-11-19T10:00:00Z" });
const said = (id: number) => ({ ...card(id), brief: "long", director: "director" });
/** The gateway's listing of `total` cards, the latest first: as many as asked. */
const listing = (total: number) => gateway.on("GET /api/cards", ({ query }: { query: { limit: number } }) =>
  ({ cards: Array.from({ length: Math.min(query.limit, total) }, (_, i) => said(total - i)), total, activity: { [total]: { word: "running", handler: "x" } }, outs: { [total]: ["lead"] }, board_name: "", state_label: "" }));
const asked = () => gateway.to("GET /api/cards").map((c) => c.query);
const entry = (state: unknown) => window.history.replaceState(state, "");
const mountShown = async (query: Record<string, string> = {}) => { nuxt.route.query = query; const m = await mountComposable(useCardsShown); await settle(); return m; };

test("the latest fifty cards are read, then fifty more each time the reader nears their end, up to what a listing gives", async () => {
  listing(230);
  entry({ position: 3 });
  const { result, unmount } = await mountShown();
  assert.deepEqual([asked(), result.data.value!.cards.length, result.more.value], [[{ limit: 50 }], 50, true]);
  result.further();
  assert.equal(result.data.value!.cards.length, 50, "those there stay while the rest is read");
  result.further();   // asked again before the answer
  await settle();
  assert.deepEqual([asked().slice(1), result.data.value!.cards.length], [[{ limit: 100 }], 100]);
  for (let i = 0; i < 4; i++) { result.further(); await settle(); }
  assert.deepEqual([asked().at(-1), result.data.value!.cards.length, result.more.value], [{ limit: 200 }, 200, false]);
  assert.deepEqual(window.history.state, { position: 3, rows: 200 });
  await unmount();
});

test("of a card, what its row draws alone is kept; a listing read whole has no more to give", async () => {
  listing(2);
  entry(null);
  const { result, unmount } = await mountShown();
  assert.deepEqual(result.data.value, { shown: "current", cards: [card(2), card(1)], activity: { 2: { word: "running" } }, outs: { 2: ["lead"] }, total: 2 });
  result.further();
  await settle();
  assert.deepEqual([result.more.value, asked()], [false, [{ limit: 50 }]]);
  await unmount();
});

test("the page returned to is read as long as it was left, but for a reload, whose server drew the first fifty", async () => {
  listing(230);
  entry({ rows: 150 });
  const returned = await mountShown();
  assert.deepEqual(asked(), [{ limit: 150 }]);
  await returned.unmount();
  nuxt.hydrating = true;
  const reloaded = await mountShown();
  assert.deepEqual(asked().at(-1), { limit: 50 });
  await reloaded.unmount();
  entry(null);
});

test("a filter is read from its latest fifty, by the brick; what is there answers the filter it was read for until then", async () => {
  listing(230);
  entry(null);
  const { result, unmount } = await mountShown();
  result.further();
  await settle();
  entry(null);   // the entry `show` replaces holds no count
  for (const [filter, query] of [["archived", { limit: 50, archived: "true" }], ["frozen", { limit: 50, paused: "true" }], ["current", { limit: 50 }]] as const) {
    const was = result.data.value!.shown;
    await result.show(filter);
    assert.deepEqual([result.shown.value, result.data.value!.shown], [filter, was]);
    await settle();
    assert.deepEqual([asked().at(-1), result.data.value!.shown], [query, filter]);
  }
  await unmount();
});

test("« À vous » is what awaits the Director, whole and with its word, and no listing is read", async () => {
  gateway.on("GET /api/cards/awaiting", { cards: [{ card: said(7), word: "asks", since: "2026-11-19T10:00:00Z" }, { card: said(3), word: "awaits" }] });
  const { result, unmount } = await mountShown({ mine: "1" });
  assert.deepEqual(result.data.value, { shown: "mine", cards: [card(7), card(3)], activity: { 3: { word: "awaits" }, 7: { word: "asks" } }, total: 2 });
  assert.deepEqual([asked(), result.more.value], [[], false]);
  await unmount();
});
