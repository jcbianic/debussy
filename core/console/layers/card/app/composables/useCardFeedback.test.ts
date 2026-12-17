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

test("349:C2 a decision sent with the review carries the files of each comment, in base64, as the comments route takes them", async () => {
  fresh();
  const options = [{ id: "ok", label: "Valider", green: true, note: false }, { id: "fix", label: "Corriger", green: false, note: true }];
  gateway.on("GET /api/cards/9", { card: { id: 9 }, groups, handler: null, seen: 3, gate: 0, journal: [], awaited: [{ id: "validation", label: "Validation", options, deposits: [{ id: 5 }] }] });
  gateway.on("POST /api/cards/9/decisions", {});
  const { result, unmount } = await mountComposable(() => useCardFeedback(() => "9"));
  await settle();
  result.add(item({ mark: "adjust", text: "voir joint", files: [new File(["abc"], "a.txt", { type: "text/plain" })] }));
  result.open();
  assert.equal(result.back.value?.option.id, "fix");
  assert.equal(await result.send("Bilan", true), true);
  const body = gateway.to("POST /api/cards/9/decisions")[0]!.body as { note: string; seen: number; comments: { files: { name: string; data: string }[] }[] };
  assert.deepEqual({ note: body.note, seen: body.seen, name: body.comments[0]!.files[0]!.name, data: body.comments[0]!.files[0]!.data }, { note: "Bilan", seen: 3, name: "a.txt", data: "YWJj" });
  assert.equal(result.count.value, 0);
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

test("a plain send that goes through clears the refusal STALE a way-back send had left", async () => {
  fresh();
  const options = [{ id: "ok", label: "Valider", green: true, note: false }, { id: "fix", label: "Corriger", note: true, green: false }];
  let reads = 0;
  const line = { id: 9, actor_name: "V", at: "2026-12-04T10:00:00Z", kind: "note", text: "x" };
  gateway.on("GET /api/cards/12", () => ({ card: { id: 12 }, groups, handler: null, seen: ++reads > 1 ? 4 : 3, gate: reads > 1 ? 9 : 0, journal: [line], awaited: [{ id: "validation", label: "Validation", options, deposits: [{ id: 5 }] }] }));
  gateway.on("POST /api/cards/12/decisions", () => { throw Object.assign(new Error("stale"), { data: { code: "STALE" } }); });
  gateway.on("POST /api/cards/12/comments", {});
  const { result, unmount } = await mountComposable(() => useCardFeedback(() => "12"));
  await settle();
  result.add(item({ mark: "adjust" }));
  result.open();
  assert.equal(await result.send("", true), false);
  assert.ok(result.stale.value);
  assert.equal(await result.send("", false), true);
  assert.equal(result.stale.value, null);
  await unmount();
});

test("a failure of one send is not shown again once the other kind of send went through", async () => {
  fresh();
  const options = [{ id: "ok", label: "Valider", green: true, note: false }, { id: "fix", label: "Corriger", note: true, green: false }];
  gateway.on("GET /api/cards/13", { card: { id: 13 }, groups, handler: null, seen: 3, gate: 0, journal: [], awaited: [{ id: "validation", label: "Validation", options, deposits: [{ id: 5 }] }] });
  gateway.on("POST /api/cards/13/decisions", () => { throw new Error("réseau"); });
  gateway.on("POST /api/cards/13/comments", {});
  const { result, unmount } = await mountComposable(() => useCardFeedback(() => "13"));
  await settle();
  result.add(item({ mark: "adjust" }));
  result.open();
  assert.equal(await result.send("", true), false);
  assert.match(result.sendFailure.value, /réseau/);
  assert.equal(await result.send("", false), true);
  assert.equal(result.sendFailure.value, "");
  await unmount();
});

const awaiting = (card: string) => {
  const options = [{ id: "ok", label: "Valider", green: true, note: false }, { id: "fix", label: "Corriger", note: true, green: false }];
  gateway.on(`GET /api/cards/${card}`, { card: { id: Number(card) }, groups, handler: null, seen: 3, gate: 0, journal: [], awaited: [{ id: "validation", label: "Validation", options, deposits: [{ id: 5 }] }] });
};

test("349:C1 once worked out, the way back follows the buffer: a bare « conform » then an adjust proposes it, and the adjust marked « conform » takes it back", async () => {
  fresh();
  awaiting("14");
  const { result, unmount } = await mountComposable(() => useCardFeedback(() => "14"));
  await settle();
  result.add(item({ artifact: 5, mark: "conform", text: "", line: 1 }));
  result.open();
  assert.equal(result.back.value, null);
  result.add(item({ artifact: 5, mark: "adjust", text: "", line: 2 }));
  await settle();
  assert.equal((result.back.value as { option: { id: string } } | null)?.option.id, "fix");
  result.add(item({ artifact: 5, mark: "conform", text: "", line: 2 }));   // the mark takes the place of the adjust, which said nothing else
  await settle();
  assert.equal(result.back.value, null);
  await unmount();
});

test("the way back is not worked out before the window or the form asks for it, and `seen` is not read again when the buffer changes", async () => {
  fresh();
  awaiting("15");
  gateway.on("POST /api/cards/15/decisions", {});
  const { result, unmount } = await mountComposable(() => useCardFeedback(() => "15"));
  await settle();
  result.add(item({ mark: "adjust" }));
  assert.equal(result.back.value, null, "nothing opened yet");
  result.open();
  result.add(item({ text: "autre", line: 3 }));
  await settle();
  assert.equal(await result.send("", true), true);
  assert.equal((gateway.to("POST /api/cards/15/decisions")[0]!.body as { seen: number }).seen, 3);
  await unmount();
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
