import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { mountComposable, tick, startEach } from "../../../../test/composable.ts";
import { useCardDrafts } from "./useCardDrafts.ts";

startEach(import.meta.url);

const store = new Map<string, string>();
const storage = { getItem: (k: string) => store.get(k) ?? null, setItem: (k: string, v: string) => { store.set(k, v); }, removeItem: (k: string) => { store.delete(k); } };
const keeping = (s: unknown) => Object.defineProperty(globalThis, "sessionStorage", { configurable: true, value: s });

const ANSWER = { option: "keep", other: false, note: "Trop large." };
const SHOT = { artifact: 4, validated: false, text: "Déborde" };

test("a draft survives a remount", async () => {
  store.clear();
  keeping(storage);
  const first = await mountComposable(() => useCardDrafts(() => "42"));
  await tick(0);
  first.result.answers.value = { 7: { mobile: ANSWER } };
  first.result.captures.value = { "board|mobile": SHOT };
  await first.unmount();
  const again = await mountComposable(() => useCardDrafts(() => "42"));
  await tick(0);
  assert.deepEqual(again.result.answers.value, { 7: { mobile: ANSWER } });
  assert.deepEqual(again.result.captures.value, { "board|mobile": SHOT });
  again.result.answers.value = {};
  again.result.captures.value = {};
  assert.equal(store.has("debussy:card:42:drafts"), false);
  await again.unmount();
});

test("a card's drafts are not another's", async () => {
  store.clear();
  keeping(storage);
  store.set("debussy:card:43:drafts", JSON.stringify({ answers: {}, captures: { "page|desktop": SHOT } }));
  const id = ref("42");
  const { result, unmount } = await mountComposable(() => useCardDrafts(() => id.value));
  await tick(0);
  result.answers.value = { 7: { mobile: ANSWER } };
  id.value = "43";
  await tick(0);
  assert.deepEqual(result.answers.value, {});
  assert.deepEqual(result.captures.value, { "page|desktop": SHOT });
  assert.deepEqual(JSON.parse(store.get("debussy:card:42:drafts")!).answers, { 7: { mobile: ANSWER } });
  await unmount();
});

test("a browser that keeps nothing still works", async () => {
  const broken = () => { throw new Error("denied"); };
  keeping({ getItem: broken, setItem: broken, removeItem: broken });
  const { result, unmount } = await mountComposable(() => useCardDrafts(() => "42"));
  await tick(0);
  result.captures.value = { "board|mobile": SHOT };
  assert.deepEqual(result.captures.value, { "board|mobile": SHOT });
  await unmount();
  keeping(undefined);
  const none = await mountComposable(() => useCardDrafts(() => "42"));
  await tick(0);
  none.result.answers.value = { 7: { mobile: ANSWER } };
  assert.deepEqual(none.result.answers.value, { 7: { mobile: ANSWER } });
  await none.unmount();
  keeping(storage);
});

test("what is begun in a box survives a remount and is forgotten once the box has none left", async () => {
  store.clear();
  keeping(storage);
  const BOX = { drafts: { q1: ANSWER }, prints: { q1: "p1" } };
  const first = await mountComposable(() => useCardDrafts(() => "42"));
  await tick(0);
  first.result.boxes.value = { "plan:a": BOX };
  assert.equal(JSON.parse(store.get("debussy:card:42:drafts")!).boxes["plan:a"].prints.q1, "p1");
  await first.unmount();
  const again = await mountComposable(() => useCardDrafts(() => "42"));
  await tick(0);
  assert.deepEqual(again.result.boxes.value, { "plan:a": BOX });
  again.result.boxes.value = {};
  assert.equal(store.has("debussy:card:42:drafts"), false);
  await again.unmount();
});
