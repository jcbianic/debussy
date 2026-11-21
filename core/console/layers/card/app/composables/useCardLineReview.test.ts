import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, tick, startEach } from "../../../../test/composable.ts";
import { cardLineStore } from "../utils/cards.ts";
import { useCardLineReview } from "./useCardLineReview.ts";

startEach(import.meta.url);

const use = (refresh = async () => {}, active = true) => useCardLineReview(() => "42", () => 5, () => active, refresh);
const lines = () => gateway.on("GET /api/cards/42/artifacts/5/source", { lines: ["un", "deux", "trois"] });

test("the file is read once, line by line, when it has a margin; not when it has none", async () => {
  lines();
  const open = await mountComposable(() => use());
  await tick(0);
  assert.deepEqual(open.result.lines.value, ["un", "deux", "trois"]);
  await open.unmount();
  const shut = await mountComposable(() => use(async () => {}, false));
  await tick(0);
  assert.equal(shut.result.lines.value, null);
  assert.equal(gateway.to("GET /api/cards/42/artifacts/5/source").length, 1);
  await shut.unmount();
});

test("the queue survives a remount, and is the artifact's own", async () => {
  lines();
  const first = await mountComposable(() => use());
  await tick(0);
  first.result.enqueue({ artifact: 5, line: 2, text: "Pourquoi deux ?" });
  await tick(0);
  assert.ok(globalThis.sessionStorage?.getItem(cardLineStore("42", 5))?.includes("Pourquoi deux ?"));
  await first.unmount();
  const again = await mountComposable(() => use());
  await tick(0);
  assert.deepEqual(again.result.queue.value, [{ artifact: 5, line: 2, text: "Pourquoi deux ?" }]);
  assert.equal(globalThis.sessionStorage?.getItem(cardLineStore("42", 6)) ?? null, null);
  again.result.amend(0, "Et trois ?");
  assert.equal(again.result.queue.value[0]!.text, "Et trois ?");
  again.result.discard(0);
  await tick(0);
  assert.equal(globalThis.sessionStorage?.getItem(cardLineStore("42", 5)) ?? null, null);
  await again.unmount();
});

test("sent: emptied and read again", async () => {
  lines();
  gateway.on("POST /api/cards/42/comments", { n: 1 });
  let read = 0;
  const { result, unmount } = await mountComposable(() => use(async () => { read += 1; }));
  await tick(0);
  result.enqueue({ artifact: 5, line: 1, text: "Un." });
  result.enqueue({ artifact: 5, line: 3, text: "Trois." });
  assert.ok(await result.send());
  assert.deepEqual(gateway.to("POST /api/cards/42/comments")[0]!.body, [{ artifact: 5, line: 1, text: "Un." }, { artifact: 5, line: 3, text: "Trois." }]);
  assert.equal(gateway.to("POST /api/cards/42/comments").length, 1, "one batch");
  assert.deepEqual(result.queue.value, []);
  assert.equal(read, 1);
  await unmount();
});

test("a failure keeps the queue, and says why", async () => {
  lines();
  gateway.on("POST /api/cards/42/comments", () => { throw gateway.failure(422, "ligne 9 hors du fichier"); });
  let read = 0;
  const { result, unmount } = await mountComposable(() => use(async () => { read += 1; }));
  await tick(0);
  result.enqueue({ artifact: 5, line: 9, text: "Hors fichier." });
  assert.ok(!(await result.send()));
  assert.equal(result.queue.value.length, 1);
  assert.match(result.sendFailure.value, /ligne 9/);
  assert.equal(read, 0);
  await unmount();
});

test("a queued line comment keeps its files in the page and not in the storage; sent, they go as uploads", async () => {
  lines();
  const store = new Map<string, string>();
  Object.defineProperty(globalThis, "sessionStorage", { configurable: true, value: { getItem: (k: string) => store.get(k) ?? null, setItem: (k: string, v: string) => { store.set(k, v); }, removeItem: (k: string) => { store.delete(k); } } });
  gateway.on("POST /api/cards/42/comments", { count: 1, told: "ok", why: "", text: "" });
  gateway.on("GET /api/cards/42", {});
  const { result, unmount } = await mountComposable(() => use());
  await tick(0);
  const photo = new File(["bonjour"], "photo.png");
  result.enqueue({ artifact: 5, line: 2, text: "Voir", files: [photo] });
  await tick(0);
  assert.deepEqual(JSON.parse(store.get(cardLineStore("42", 5))!), [{ artifact: 5, line: 2, text: "Voir" }]);
  result.amend(0, "Voir bis");
  assert.deepEqual(result.queue.value[0]!.files, [photo]);
  assert.equal(await result.send(), true);
  assert.deepEqual(gateway.to("POST /api/cards/42/comments").at(-1)!.body, [{ artifact: 5, line: 2, text: "Voir bis", files: [{ name: "photo.png", data: "Ym9uam91cg==" }] }]);
  await unmount();
});
