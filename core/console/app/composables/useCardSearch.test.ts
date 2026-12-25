import { test } from "node:test";
import assert from "node:assert/strict";
import { shallowRef } from "vue";
import { gateway, mountComposable, settle, startEach, tick } from "../../test/composable.ts";
import { useCardSearch as search } from "./useCardSearch.ts";

startEach(import.meta.url);

const found = (id: number, title = `Carte ${id}`) => ({ id, title, board: "self", board_name: "Self", state: "draft", state_label: "Brouillon", archived: false });
const type = async (term: { value: string }, text: string) => { term.value = text; await settle(); };
const ROUTE = "GET /api/cards/search";

test("an empty term, or one character that is not a number, asks nothing; a number does", async () => {
  gateway.on(ROUTE, { cards: [found(7)] });
  const term = shallowRef("");
  const { result, unmount } = await mountComposable(() => search(term));
  const ids = () => result.cards.value.map((c) => c.id);   // read through a function: an assert on the value would narrow it
  await type(term, "a"); await tick(500);
  assert.equal(gateway.to(ROUTE).length, 0);
  assert.deepEqual(ids(), []);
  await type(term, "7");
  assert.equal(gateway.to(ROUTE).length, 1);
  assert.deepEqual(ids(), [7]);
  await type(term, "#7");
  assert.equal(gateway.to(ROUTE).length, 2);
  await unmount();
});

test("the first letters ask at once; those typed before their answer make one request, for the word typed by then", async () => {
  const answers: (() => void)[] = [];
  gateway.on(ROUTE, (call: { query?: Record<string, unknown> }) => new Promise((done) => { answers.push(() => done({ cards: [found(String(call.query?.q).length)] })); }));
  const term = shallowRef("");
  const { result, unmount } = await mountComposable(() => search(term));
  await type(term, "pa");
  await type(term, "pal"); await tick(50);
  await type(term, "pale"); await tick(50);
  assert.deepEqual(gateway.to(ROUTE).map((c) => c.query), [{ q: "pa", limit: 8 }]);
  answers[0]!(); await settle();
  assert.deepEqual(gateway.to(ROUTE).map((c) => c.query?.q), ["pa", "pale"]);
  assert.deepEqual([result.cards.value, result.answered.value], [[], false], "the answer to a term no longer typed is not shown");
  answers[1]!(); await settle();
  assert.deepEqual(result.cards.value.map((c) => c.id), [4]);
  await unmount();
});

test("an older answer arriving after a newer one does not replace it; the last answer stays while the next request runs", async () => {
  const release: Record<string, () => void> = {};
  gateway.on(ROUTE, (call: { query?: Record<string, unknown> }) => {
    const q = String(call.query?.q);
    return new Promise((done) => { release[q] = () => done({ cards: [found(q === "aa" ? 1 : 2)] }); });
  });
  const term = shallowRef("");
  const { result, unmount } = await mountComposable(() => search(term));
  await type(term, "aa");
  await type(term, "bb"); await tick(150);
  release.bb!(); await settle();
  assert.deepEqual(result.cards.value.map((c) => c.id), [2]);
  release.aa!(); await settle();
  assert.deepEqual(result.cards.value.map((c) => c.id), [2]);
  await type(term, "cc");
  assert.deepEqual(result.cards.value.map((c) => c.id), [2]);
  release.cc!(); await settle();
  await unmount();
});

test("a failure gives no card and no error", async () => {
  gateway.on(ROUTE, () => { throw gateway.failure(500, "down"); });
  const term = shallowRef("");
  const { result, unmount } = await mountComposable(() => search(term));
  await type(term, "pa");
  assert.deepEqual(result.cards.value, []);
  assert.equal(result.answered.value, false);
  await unmount();
});

test("clearing the term empties the list at once, and says it answered once a search came back", async () => {
  gateway.on(ROUTE, { cards: [found(3)] });
  const term = shallowRef("");
  const { result, unmount } = await mountComposable(() => search(term));
  await type(term, "pa");
  assert.equal(result.answered.value, true);
  await type(term, "");
  assert.deepEqual(result.cards.value, []);
  assert.equal(result.answered.value, false);
  await unmount();
});
