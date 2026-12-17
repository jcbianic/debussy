// The region of a card's review buffer on the fake gateway (ADR 0104 D3): it reads the card by the key the page reads (card-<n>), reads the buffer, draws
// « Terminer la revue (n) » or the send of « Tout vu », and sends alone: one `POST /comments`, the summary first, then the items.
import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { gateway, nuxt, settle, startEach } from "../../../../../test/composable.ts";
import { cardFeedbackStore } from "../../utils/cardFeedback.ts";
import FeedbackRegion from "./FeedbackRegion.vue";

startEach(import.meta.url);

const store = new Map<string, string>();
const keep = (card: string, items: unknown[]) => {
  store.clear();
  store.set(cardFeedbackStore(card), JSON.stringify(items));
  Object.defineProperty(globalThis, "sessionStorage", { configurable: true, value: { getItem: (k: string) => store.get(k) ?? null, setItem: (k: string, v: string) => { store.set(k, v); }, removeItem: (k: string) => { store.delete(k); } } });
};
const DETAIL = { card: { id: 7 }, awaited: [], handler: { label: "Vivaldi" }, groups: [{ types: [{ type: "framing", label: "Cadrage", versions: [{ n: 1, deposits: [{ id: 5 }] }] }] }] };
const item = (text: string) => ({ artifact: 5, type: "framing", version: 1, text });

test("with a buffer kept for the card, « Terminer la revue (n) » counts what goes", async () => {
  keep("7", [item("Un"), item("Deux")]);
  gateway.on("GET /api/cards/7", DETAIL);
  const { find, unmount } = await mount(FeedbackRegion, { card: "7" });
  await settle();
  assert.equal(find("[data-test=review-finish-count]")!.textContent, "2");
  assert.match(find(".card-review-pop__lead")!.textContent!, /Vivaldi/);
  unmount();
});

test("the send is one POST of the summary then the items, and it empties the buffer", async () => {
  keep("7", [item("Un"), item("Deux")]);
  gateway.on("GET /api/cards/7", DETAIL);
  gateway.on("POST /api/cards/7/comments", {});
  const { find, unmount } = await mount(FeedbackRegion, { card: "7" });
  await settle();
  const summary = find(".card-review-pop textarea") as HTMLTextAreaElement | null;
  if (summary) { summary.value = "Bilan"; summary.dispatchEvent(new Event("input")); }
  find("[data-test=review-finish-pop]")!.dispatchEvent(new Event("submit", { cancelable: true }));
  await settle();
  const posts = gateway.to("POST /api/cards/7/comments");
  assert.equal(posts.length, 1);
  const body = posts[0]!.body as { text: string }[];
  assert.deepEqual(body.map((c) => c.text).slice(-2), ["Un", "Deux"]);
  assert.equal(find("[data-test=review-finish]"), null, "the buffer is empty: nothing to finish");
  assert.equal(store.get(cardFeedbackStore("7")), undefined);
  unmount();
});

test("a refusal keeps the buffer and is said in the window", async () => {
  keep("7", [item("Un")]);
  gateway.on("GET /api/cards/7", DETAIL);
  gateway.on("POST /api/cards/7/comments", () => { throw new Error("refusé"); });
  const { find, unmount } = await mount(FeedbackRegion, { card: "7" });
  await settle();
  find("[data-test=review-finish-pop]")!.dispatchEvent(new Event("submit", { cancelable: true }));
  await settle();
  assert.equal(find("[data-test=review-finish-count]")!.textContent, "1");
  assert.match(find("[data-test=review-finish-pop]")!.textContent!, /refus/);
  unmount();
});

test("nothing waiting draws nothing for the button; the « seen » shape says there is nothing to send", async () => {
  keep("7", []);
  gateway.on("GET /api/cards/7", DETAIL);
  const button = await mount(FeedbackRegion, { card: "7" });
  await settle();
  assert.equal(button.find("[data-test=review-finish]"), null);
  const seen = await mount(FeedbackRegion, { card: "7", shape: "seen" });
  await settle();
  assert.equal(seen.find("[data-test=card-seen-form]"), null);
  assert.match(seen.find(".card-seen__lead")!.textContent!, /\S/);
  button.unmount(); seen.unmount();
});

test("the « seen » shape draws the send form of « Tout vu » when something waits", async () => {
  keep("7", [item("Un")]);
  gateway.on("GET /api/cards/7", DETAIL);
  const { find, unmount } = await mount(FeedbackRegion, { card: "7", shape: "seen" });
  await settle();
  assert.ok(find("[data-test=card-seen-form]"));
  assert.ok(find("[data-test=card-seen-send]"));
  unmount();
});

test("`always` keeps the button where a bar has its place, off while nothing waits", async () => {
  keep("7", []);
  gateway.on("GET /api/cards/7", DETAIL);
  const { find, unmount } = await mount(FeedbackRegion, { card: "7", always: true });
  await settle();
  assert.ok((find("[data-test=review-finish]") as HTMLButtonElement).disabled);
  unmount();
});

// A card « À valider »: the decision « Validation » awaits the deposit 5; the verdict band is where the review ends (card 560).
const OPTIONS = [{ id: "ok", label: "Valider", green: true, note: false }, { id: "fix", label: "Corriger", green: false, note: true }];
const AWAITING = { ...DETAIL, seen: 12, gate: 0, journal: [], awaited: [{ id: "validation", label: "Validation", options: OPTIONS, deposits: [{ id: 5 }] }] };

test("560:C2 where a verdict waits, the review has no send of its own: each shape leads to the band, and `go` asks for it", async () => {
  keep("7", [item("Un"), item("Deux")]);
  gateway.on("GET /api/cards/7", AWAITING);
  for (const shape of ["button", "block", "seen"] as const) {
    const { find, unmount } = await mount(FeedbackRegion, { card: "7", shape });
    await settle();
    assert.equal(find("[data-test=review-finish]"), null, shape);
    assert.equal(find("[data-test=card-seen-send]"), null, shape);
    assert.equal(find("[data-test=verdict-link]")!.textContent!.trim(), "Conclure au verdict (2)", shape);
    unmount();
  }
  const always = await mount(FeedbackRegion, { card: "7", always: true });
  await settle();
  assert.ok(always.find("[data-test=verdict-link]"), "a bar that keeps its place draws the link too");
  always.unmount();
});

test("560:C2 the link unfolds the band, and leads to the card's page where none is drawn", async () => {
  keep("7", [item("Un")]);
  gateway.on("GET /api/cards/7", AWAITING);
  const { find, unmount } = await mount(FeedbackRegion, { card: "7" });
  await settle();
  (find("[data-test=verdict-link]") as HTMLElement).click();
  await settle();
  assert.deepEqual(nuxt.navigations, ["/cards/7"]);
  unmount();
});

test("560:C6 with no verdict waiting, « Terminer la revue (n) » is there and sends, with no « Envoyer et corriger »", async () => {
  keep("7", [item("Un")]);
  gateway.on("GET /api/cards/7", { ...AWAITING, awaited: [] });
  gateway.on("POST /api/cards/7/comments", {});
  const { find, unmount } = await mount(FeedbackRegion, { card: "7" });
  await settle();
  assert.equal(find("[data-test=verdict-link]"), null);
  assert.doesNotMatch(find("[data-test=review-finish-pop]")!.textContent!, /Envoyer et/);
  find("[data-test=review-finish-pop]")!.dispatchEvent(new Event("submit", { cancelable: true }));
  await settle();
  assert.equal(gateway.to("POST /api/cards/7/comments").length, 1);
  unmount();
});

test("560:C7 a verdict held back by a questionnaire still unanswered leaves the review its own send", async () => {
  keep("7", [item("Un")]);
  const groups = [{ types: [{ type: "questions", label: "Questions", open: 2, versions: [{ n: 1, deposits: [{ id: 5 }] }] }] }];
  gateway.on("GET /api/cards/7", { ...AWAITING, groups });
  const { find, unmount } = await mount(FeedbackRegion, { card: "7" });
  await settle();
  assert.equal(find("[data-test=verdict-link]"), null);
  assert.ok(find("[data-test=review-finish]"));
  unmount();
});

test("415:C11 the window lists what the handler will read, a strike worded as it is sent", async () => {
  keep("7", [{ ...item("trop long"), line: 43, strike: true, excerpt: "trois choses" }, { ...item("à revoir"), line: 5 }]);
  gateway.on("GET /api/cards/7", DETAIL);
  const { find, findAll, unmount } = await mount(FeedbackRegion, { card: "7" });
  await settle();
  assert.equal(find("[data-test=review-finish-reads-title]")!.textContent, "Ce que Vivaldi lira");
  assert.deepEqual(findAll("[data-test=review-finish-read]").map((r) => r.textContent!.replace(/\s+/g, " ").trim()), ["L43 sur « trois choses » · Supprimer “trois choses”. trop long", "L5 à revoir"]);
  unmount();
});

test("560:C5 the same rule leads to the band with only the diff's comments waiting: the places of the pieces lead there too", async () => {
  keep("7", []);
  store.set("debussy:card:7:review", JSON.stringify([{ path: "core/tri.py", line: 5, side: "new", text: "un" }]));
  gateway.on("GET /api/cards/7", AWAITING);
  const { find, unmount } = await mount(FeedbackRegion, { card: "7", shape: "block" });
  await settle();
  assert.equal(find("[data-test=verdict-link]")!.textContent!.trim(), "Conclure au verdict (1)");
  unmount();
});
