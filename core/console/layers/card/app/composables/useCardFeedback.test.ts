import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, mountComposable, settle, startEach } from "../../../../test/composable.ts";
import { cardFeedbackStore, type CardFeedbackItem } from "../utils/cardFeedback.ts";
import type { CardDetail } from "../utils/cards.ts";
import { useCardFeedback } from "./useCardFeedback.ts";

startEach(import.meta.url);

const store = new Map<string, string>();
/** An empty storage of our own: other files run in the same process and set theirs. */
const fresh = () => {
  store.clear();
  Object.defineProperty(globalThis, "sessionStorage", { configurable: true, value: { getItem: (k: string) => store.get(k) ?? null, setItem: (k: string, v: string) => { store.set(k, v); }, removeItem: (k: string) => { store.delete(k); } } });
};

const groups = [{ types: [{ type: "framing", label: "Cadrage", versions: [{ n: 1, deposits: [{ id: 5 }, { id: 6, pruned: true }] }] }] }] as unknown as CardDetail["groups"];
/** The composable reads the card itself, under the key the page reads: the fake gateway answers its read with the groups and the handler. */
const use = (card = "42", handler: { label: string } | null = { label: "Vivaldi" }, shown: CardDetail["groups"] = groups) => {
  gateway.on(`GET /api/cards/${card}`, { card: { id: Number(card) }, groups: shown, handler });
  return useCardFeedback(() => card);
};
const item = (extra: Partial<CardFeedbackItem> = {}): CardFeedbackItem => ({ artifact: 5, type: "framing", version: 1, text: "Pourquoi ?", ...extra });

test("an item is added, amended and discarded, and the buffer is kept for the card", async () => {
  fresh();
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

test("a second mark on the same capture replaces the first in the buffer, and the kept buffer says so", async () => {
  fresh();
  const { result, unmount } = await mountComposable(() => use("5"));
  result.add(item({ text: "", mark: "conform" }));
  result.add(item({ text: "Trop sombre.", mark: "adjust" }));
  assert.deepEqual(result.items.value.map((i) => [i.text, i.mark]), [["Trop sombre.", "adjust"]]);
  result.add(item({ text: "", mark: "conform" }));
  assert.deepEqual(result.items.value.map((i) => [i.text, i.mark]), [["Trop sombre.", undefined], ["", "conform"]]);
  assert.equal(JSON.parse(store.get(cardFeedbackStore("5"))!).length, 2);
  await unmount();
});

test("two mounts on the same card read the same buffer, and it comes back after a remount", async () => {
  fresh();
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
  fresh();
  const first = await mountComposable(() => use("3"));
  first.result.add(item({ files: [new File(["x"], "photo.png")] }));
  assert.deepEqual(JSON.parse(store.get(cardFeedbackStore("3"))!), [{ artifact: 5, type: "framing", version: 1, text: "Pourquoi ?", attached: ["photo.png"] }]);
  await first.unmount();
  const again = await mountComposable(() => use("3"));
  assert.deepEqual(again.result.rows.value[0]!.rows[0]!.flags, ["lost"]);
  await again.unmount();
});

test("one send makes one request with the sendable items, empties the buffer and reads the card again", async () => {
  fresh();
  gateway.on("POST /api/cards/4/comments", { count: 2 });
  const { result, unmount } = await mountComposable(() => use("4"));
  await settle();
  const before = gateway.to("GET /api/cards/4").length;
  result.add(item({ line: 1, text: "Ligne", quote: "un" }));
  result.add(item({ text: "Boîte", box: "b1" }));
  assert.equal(await result.send(), true);
  assert.equal(gateway.to("POST /api/cards/4/comments").length, 1);
  assert.deepEqual(gateway.to("POST /api/cards/4/comments")[0]!.body, [{ artifact: 5, text: "Ligne", line: 1 }, { artifact: 5, text: "Boîte", box: "b1" }]);
  assert.equal(result.count.value, 0);
  await settle();
  assert.equal(gateway.to("GET /api/cards/4").length, before + 1, "the card is read again");
  await unmount();
});

test("the review's summary goes first in the same request, as a comment on the first item's artifact as a whole", async () => {
  fresh();
  gateway.on("POST /api/cards/7/comments", { count: 2 });
  const { result, unmount } = await mountComposable(() => use("7"));
  result.add(item({ line: 3, text: "Ligne", quote: "trois" }));
  assert.equal(await result.send("  Bien dans l'ensemble.  "), true);
  assert.deepEqual(gateway.to("POST /api/cards/7/comments")[0]!.body, [{ artifact: 5, text: "Bien dans l'ensemble." }, { artifact: 5, text: "Ligne", line: 3 }]);
  await unmount();
});

test("a pruned or gone item is left out of the send and stays in the buffer", async () => {
  fresh();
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
  fresh();
  gateway.on("POST /api/cards/6/comments", () => { throw gateway.failure(422, "ligne 9 hors du fichier"); });
  const { result, unmount } = await mountComposable(() => use("6"));
  await settle();
  const before = gateway.to("GET /api/cards/6").length;
  result.add(item({ line: 9 }));
  assert.equal(await result.send(), false);
  assert.equal(result.count.value, 1);
  assert.match(result.sendFailure.value, /ligne 9/);
  await settle();
  assert.equal(gateway.to("GET /api/cards/6").length, before, "no read after a refusal");
  await unmount();
});

test("the files of an item go as uploads", async () => {
  fresh();
  gateway.on("POST /api/cards/7/comments", { count: 1 });
  const { result, unmount } = await mountComposable(() => use("7"));
  result.add(item({ text: "Voir", files: [new File(["bonjour"], "photo.png")] }));
  await result.send();
  assert.deepEqual(gateway.to("POST /api/cards/7/comments")[0]!.body, [{ artifact: 5, text: "Voir", files: [{ name: "photo.png", data: "Ym9uam91cg==" }] }]);
  await unmount();
});

test("the send is for the handler, else for the session that made the artifact, else for nobody", async () => {
  fresh();
  const withAuthor = [{ types: [{ type: "framing", label: "Cadrage", versions: [{ n: 1, deposits: [{ id: 5, actor_kind: "session", actor_name: "Bach" }] }] }] }];
  const one = await mountComposable(() => use("8", null, withAuthor as never));
  await settle();
  one.result.add(item());
  assert.equal(one.result.to.value, "Bach");
  await one.unmount();
  fresh();
  const two = await mountComposable(() => use("9"));
  await settle();
  two.result.add(item());
  assert.equal(two.result.to.value, "Vivaldi");
  await two.unmount();
  fresh();
  const none = await mountComposable(() => use("10", null));
  await settle();
  none.result.add(item());
  assert.equal(none.result.to.value, "");
  await none.unmount();
});

test("the storage is read once mounted: the first render draws an empty buffer, as the server did", async () => {
  fresh();
  store.set(cardFeedbackStore("9"), JSON.stringify([item({ text: "Gardé" })]));
  let first = -1;
  const { result, unmount } = await mountComposable(() => { const r = use("9"); first = r.items.value.length; return r; });
  assert.equal(first, 0, "nothing read in the setup");
  assert.deepEqual(result.items.value.map((i) => i.text), ["Gardé"], "read once mounted");
  await unmount();
});

test("a zone item is sent with its zone and no mark", async () => {
  fresh();
  gateway.on("POST /api/cards/8/comments", { count: 1 });
  const { result, unmount } = await mountComposable(() => use("8"));
  const zone = { x: 0.34, y: 0.12, w: 0.24, h: 0.08 };
  result.add(item({ text: "Le bouton déborde", zone, quote: "Connexion · mobile" }));
  assert.equal(await result.send(), true);
  assert.deepEqual(gateway.to("POST /api/cards/8/comments")[0]!.body, [{ artifact: 5, text: "Le bouton déborde", zone }]);
  await unmount();
});

test("a zone of a prototype is sent with the size of its frame, and neither its side nor its quote", async () => {
  fresh();
  gateway.on("POST /api/cards/8/comments", { count: 1 });
  const { result, unmount } = await mountComposable(() => use("8"));
  const zone = { x: 0.34, y: 0.12, w: 0.24, h: 0.08 };
  result.add(item({ text: "Ce bouton", zone, frame: { w: 960, h: 480 }, quote: "maquette.html" }));
  assert.equal(await result.send(), true);
  assert.deepEqual(gateway.to("POST /api/cards/8/comments")[0]!.body, [{ artifact: 5, text: "Ce bouton", zone, frame: { w: 960, h: 480 } }]);
  await unmount();
});

test("a mark on a line is sent with its line, and two lines of a text keep both marks", async () => {
  fresh();
  gateway.on("POST /api/cards/8/comments", { count: 2 });
  const { result, unmount } = await mountComposable(() => use("8"));
  result.add(item({ text: "", line: 2, quote: "a", mark: "adjust" }));
  result.add(item({ text: "ok", line: 4, quote: "b", mark: "conform" }));
  assert.equal(await result.send(), true);
  assert.deepEqual(gateway.to("POST /api/cards/8/comments")[0]!.body, [{ artifact: 5, text: "", mark: "adjust", line: 2 }, { artifact: 5, text: "ok", mark: "conform", line: 4 }]);
  await unmount();
});

test("two sends of the same card at once (two buttons of the page) are one request", async () => {
  fresh();
  gateway.on("GET /api/cards/11", { card: { id: 11 }, groups, handler: null });
  gateway.on("POST /api/cards/11/comments", {});
  const a = await mountComposable(() => useCardFeedback(() => "11"));
  const b = await mountComposable(() => useCardFeedback(() => "11"));
  await settle();
  a.result.add(item());
  const [one, two] = await Promise.all([a.result.send(), b.result.send()]);
  assert.deepEqual([one, two].sort(), [false, true]);
  assert.equal(gateway.to("POST /api/cards/11/comments").length, 1);
  await a.unmount(); await b.unmount();
});

test("560 carry hands the sendable comments to the act: a success empties what went, a failure keeps the whole buffer, and the card's lock holds", async () => {
  fresh();
  gateway.on("GET /api/cards/21", { card: { id: 21 }, groups, handler: null });
  const a = await mountComposable(() => useCardFeedback(() => "21"));
  const b = await mountComposable(() => useCardFeedback(() => "21"));
  await settle();
  a.result.add(item({ text: "Bon" }));
  a.result.add(item({ artifact: 9, text: "Disparu" }));
  assert.equal(await a.result.carry(async () => false), false);
  assert.equal(a.result.count.value, 2, "an act that fails keeps the buffer");
  let taken: unknown;
  let held: boolean | undefined;
  const done = await a.result.carry(async (comments) => { taken = comments; held = await b.result.carry(async () => true); return true; });
  assert.deepEqual([done, held], [true, false], "a second carry of the card, meanwhile, does not start");
  assert.deepEqual(taken, [{ artifact: 5, text: "Bon" }]);
  assert.deepEqual(a.result.items.value.map((i) => i.text), ["Disparu"], "what went leaves, what could not go stays");
  assert.equal(await a.result.carry(async (comments) => comments.length === 0), true, "with nothing to carry, the act still runs");
  await a.unmount(); await b.unmount();
});

test("415:C10 the focus is shared by two mounts of the same card, and goes when the buffer changes", async () => {
  fresh();
  const a = await mountComposable(() => use("8"));
  const b = await mountComposable(() => use("8"));
  a.result.add(item({ line: 4 }));
  a.result.add(item({ line: 2 }));
  assert.deepEqual(a.result.numbers.value, [2, 1]);
  a.result.focus.value = 1;
  assert.equal(b.result.focus.value, 1);
  a.result.discard(0);   // an index in the buffer moves when an item goes: the focus would point at another item
  assert.equal(b.result.focus.value, null);
  await a.unmount();
  await b.unmount();
});

test("415:C10 going to an item asks for it by a new target each time, and revealing one lights it", async () => {
  fresh();
  const { result, unmount } = await mountComposable(() => use("9"));
  result.add(item({ line: 4 }));
  result.go(0);
  const first = result.target.value;
  assert.equal(first?.index, 0);
  result.go(0);
  assert.notEqual(result.target.value, first, "the same item again is a new ask");
  result.reveal(0);
  assert.equal(result.focus.value, 0);
  result.hover(null);
  assert.equal(result.focus.value, null);
  await unmount();
});

test("415:C11 a strike goes as a comment « Supprimer “…”. reason » on its lines, and tells the words it strikes (card 524)", async () => {
  fresh();
  gateway.on("POST /api/cards/8/comments", { count: 1 });
  const { result, unmount } = await mountComposable(() => use("8"));
  result.add(item({ text: "trop long", line: 43, end_line: 44, quote: "a", excerpt: "trois choses", strike: true }));
  assert.equal(await result.send(), true);
  assert.deepEqual(gateway.to("POST /api/cards/8/comments")[0]!.body, [{ artifact: 5, text: "Supprimer “trois choses”. trop long", excerpt: "trois choses", line: 43, end_line: 44 }]);
  await unmount();
});

test("415:C11 the text offers its strike while a selection is picked, and takes it back: ⌫ has an act only then", async () => {
  fresh();
  const { result, unmount } = await mountComposable(() => use("8"));
  assert.equal(result.strike.value, undefined);
  let struck = 0;
  const act = () => { struck += 1; };
  result.review.value.pick!(act);
  result.strike.value!();
  assert.equal(struck, 1);
  result.review.value.pick!(null);
  assert.equal(result.strike.value, undefined);
  await unmount();
});

test("524:C4 an item goes with its excerpt, but without it when it has a mark or it is longer than the brick keeps, and nothing is refused", async () => {
  fresh();
  gateway.on("POST /api/cards/8/comments", { count: 3 });
  const { result, unmount } = await mountComposable(() => use("8"));
  result.add(item({ line: 2, excerpt: "très", mark: "adjust", text: "" }));
  result.add(item({ line: 3, excerpt: "très largement", text: "trop long" }));
  result.add(item({ line: 4, excerpt: "m".repeat(2001), text: "long" }));
  assert.equal(await result.send(), true);
  assert.deepEqual(gateway.to("POST /api/cards/8/comments")[0]!.body, [
    { artifact: 5, text: "", mark: "adjust", line: 2 },
    { artifact: 5, text: "trop long", excerpt: "très largement", line: 3 },
    { artifact: 5, text: "long", line: 4 },
  ]);
  unmount();
});

test("543:C4 the stepping act is shared by the mounts of the card, and only the mount that gave it takes it back", async () => {
  fresh();
  const a = await mountComposable(() => use("8"));
  const b = await mountComposable(() => use("8"));
  assert.equal(a.result.steps.value, undefined);
  const mine = () => {};
  const other = () => {};
  a.result.review.value.steps!(mine);
  assert.equal(b.result.steps.value, mine);
  b.result.review.value.steps!(null, other);   // not its own: stays
  assert.equal(a.result.steps.value, mine);
  b.result.review.value.steps!(null, mine);
  assert.equal(a.result.steps.value, undefined);
  await a.unmount();
  await b.unmount();
});
