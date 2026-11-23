import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, tick, startEach } from "../../../../test/composable.ts";
import { cardFeedbackStore, type CardFeedbackItem, type CardGroup } from "../utils/cards.ts";
import { useCardFeedback } from "./useCardFeedback.ts";

startEach(import.meta.url);

const store = new Map<string, string>();
Object.defineProperty(globalThis, "sessionStorage", { configurable: true, value: { getItem: (k: string) => store.get(k) ?? null, setItem: (k: string, v: string) => { store.set(k, v); }, removeItem: (k: string) => { store.delete(k); } } });

const groups = [{ types: [{ type: "framing", label: "Cadrage", versions: [{ n: 1, deposits: [{ id: 5 }, { id: 6, pruned: true }] }] }] }] as unknown as CardGroup[];
const use = (card = "42", refresh = async () => {}) => useCardFeedback(() => card, () => groups, refresh);
const item = (extra: Partial<CardFeedbackItem> = {}): CardFeedbackItem => ({ artifact: 5, type: "framing", version: 1, text: "Pourquoi ?", ...extra });

test("an item is added, amended and discarded, and the buffer is kept for the card", async () => {
  store.clear();
  const { result, unmount } = await mountComposable(() => use("1"));
  result.add(item({ line: 2 }));
  result.add(item({ text: "Autre" }));
  assert.equal(result.count.value, 2);
  assert.ok(store.get(cardFeedbackStore("1"))?.includes("Pourquoi ?"));
  result.amend(1, "Autre bis");
  assert.equal(result.items.value[1]!.text, "Autre bis");
  result.discard(0);
  assert.deepEqual(result.items.value.map((i) => i.text), ["Autre bis"]);
  result.discard(0);
  assert.equal(store.get(cardFeedbackStore("1")), undefined);
  await unmount();
});

test("two mounts on the same card read the same buffer, and it comes back after a remount", async () => {
  store.clear();
  const a = await mountComposable(() => use("2"));
  const b = await mountComposable(() => use("2"));
  a.result.add(item());
  assert.equal(b.result.count.value, 1);
  await a.unmount();
  assert.equal(b.result.count.value, 1);
  await b.unmount();
  const again = await mountComposable(() => use("2"));
  assert.equal(again.result.count.value, 1);
  await again.unmount();
});

test("files are not kept, only their names: read back without them, the item is marked lost", async () => {
  store.clear();
  const first = await mountComposable(() => use("3"));
  first.result.add(item({ files: [new File(["x"], "photo.png")] }));
  assert.deepEqual(JSON.parse(store.get(cardFeedbackStore("3"))!), [{ artifact: 5, type: "framing", version: 1, text: "Pourquoi ?", attached: ["photo.png"] }]);
  await first.unmount();
  const again = await mountComposable(() => use("3"));
  assert.deepEqual(again.result.rows.value[0]!.rows[0]!.marks, ["lost"]);
  await again.unmount();
});

test("one send makes one request with the sendable items, empties the buffer and reads the card again", async () => {
  store.clear();
  gateway.on("POST /api/cards/4/comments", { count: 2 });
  let read = 0;
  const { result, unmount } = await mountComposable(() => use("4", async () => { read += 1; }));
  result.add(item({ line: 1, text: "Ligne", quote: "un" }));
  result.add(item({ text: "Boîte", box: "b1" }));
  assert.equal(await result.send(), true);
  assert.equal(gateway.to("POST /api/cards/4/comments").length, 1);
  assert.deepEqual(gateway.to("POST /api/cards/4/comments")[0]!.body, [{ artifact: 5, text: "Ligne", line: 1 }, { artifact: 5, text: "Boîte", box: "b1" }]);
  assert.equal(result.count.value, 0);
  assert.equal(read, 1);
  await unmount();
});

test("a pruned or gone item is left out of the send and stays in the buffer", async () => {
  store.clear();
  gateway.on("POST /api/cards/5/comments", { count: 1 });
  const { result, unmount } = await mountComposable(() => use("5"));
  result.add(item({ artifact: 6, text: "Élagué" }));
  result.add(item({ artifact: 9, text: "Disparu" }));
  result.add(item({ text: "Bon" }));
  assert.equal(result.sendable.value, 1);
  assert.equal(await result.send(), true);
  assert.deepEqual(gateway.to("POST /api/cards/5/comments")[0]!.body, [{ artifact: 5, text: "Bon" }]);
  assert.deepEqual(result.items.value.map((i) => i.text), ["Élagué", "Disparu"]);
  assert.equal(await result.send(), false);
  await unmount();
});

test("a refusal keeps the whole buffer and says why", async () => {
  store.clear();
  gateway.on("POST /api/cards/6/comments", () => { throw gateway.failure(422, "ligne 9 hors du fichier"); });
  let read = 0;
  const { result, unmount } = await mountComposable(() => use("6", async () => { read += 1; }));
  result.add(item({ line: 9 }));
  assert.equal(await result.send(), false);
  assert.equal(result.count.value, 1);
  assert.match(result.sendFailure.value, /ligne 9/);
  assert.equal(read, 0);
  await unmount();
});

test("the files of an item go as uploads", async () => {
  store.clear();
  gateway.on("POST /api/cards/7/comments", { count: 1 });
  const { result, unmount } = await mountComposable(() => use("7"));
  result.add(item({ text: "Voir", files: [new File(["bonjour"], "photo.png")] }));
  await result.send();
  assert.deepEqual(gateway.to("POST /api/cards/7/comments")[0]!.body, [{ artifact: 5, text: "Voir", files: [{ name: "photo.png", data: "Ym9uam91cg==" }] }]);
  await unmount();
});
