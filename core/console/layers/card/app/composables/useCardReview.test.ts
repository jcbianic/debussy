import { ref } from "vue";
import { test } from "node:test";
import assert from "node:assert/strict";
import { mountComposable, gateway, tick, startEach } from "../../../../test/composable.ts";
import { useCardReview } from "./useCardReview.ts";

startEach(import.meta.url);

const C1 = { path: "core/tri.py", line: 5, side: "new" as const, text: "un" };
const C2 = { path: "notes.md", line: 1, side: "new" as const, text: "deux" };
const store = new Map<string, string>();
const keep = () => Object.defineProperty(globalThis, "sessionStorage", { configurable: true, value: {
  getItem: (k: string) => store.get(k) ?? null, setItem: (k: string, v: string) => { store.set(k, v); }, removeItem: (k: string) => { store.delete(k); },
} });
const fresh = () => { store.clear(); keep(); };

test("527:C5 the queue is kept in sessionStorage and read back by a view mounted later", async () => {
  fresh();
  const first = await mountComposable(() => useCardReview(() => "42", async () => {}));
  first.result.enqueue(C1);
  first.result.enqueue(C2);
  first.result.amend(1, "deux bis");
  first.result.discard(0);
  await tick(0);
  await first.unmount();
  const again = await mountComposable(() => useCardReview(() => "42", async () => {}));
  assert.deepEqual(again.result.queue.value.map((c) => c.text), ["deux bis"]);
  await again.unmount();
});

test("another card starts with its own queue", async () => {
  fresh();
  store.set("debussy:card:42:review", JSON.stringify([C1]));
  const id = ref("42");
  const { result, unmount } = await mountComposable(() => useCardReview(() => id.value, async () => {}));
  assert.equal(result.queue.value.length, 1);
  id.value = "43";
  await tick(0);
  assert.deepEqual(result.queue.value, []);
  await unmount();
});

test("527:C5 send puts the whole queue in one request, empties it and reads the diff again", async () => {
  fresh();
  gateway.on("POST /api/cards/42/review", { count: 2, told: "ok", why: "" });
  let reread = 0;
  const { result, unmount } = await mountComposable(() => useCardReview(() => "42", async () => { reread++; }));
  result.enqueue(C1);
  result.enqueue(C2);
  assert.equal(await result.send(), true);
  assert.deepEqual(gateway.to("POST /api/cards/42/review").map((c) => c.body), [[C1, C2]]);
  assert.deepEqual(result.queue.value, []);
  assert.equal(store.has("debussy:card:42:review"), false);
  assert.equal(reread, 1);
  await unmount();
});

test("a refused batch keeps the queue and says why; an empty queue sends nothing", async () => {
  fresh();
  gateway.on("POST /api/cards/42/review", () => { throw gateway.failure(422, "Le fichier n'est pas dans le diff"); });
  const { result, unmount } = await mountComposable(() => useCardReview(() => "42", async () => {}));
  assert.equal(await result.send(), false);
  assert.equal(gateway.to("POST /api/cards/42/review").length, 0);
  result.enqueue(C1);
  assert.equal(await result.send(), false);
  assert.deepEqual(result.queue.value.map((c) => c.text), ["un"]);
  assert.match(result.sendFailure.value, /pas dans le diff/);
  await unmount();
});
