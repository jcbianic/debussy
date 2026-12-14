// The region of a card's review buffer on the fake gateway (ADR 0104 D3): it reads the card by the key the page reads (card-<n>), reads the buffer, draws
// « Terminer la revue (n) » or the send of « Tout vu », and sends alone: one `POST /comments`, the summary first, then the items.
import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { gateway, mountComposable, settle, startEach } from "../../../../../test/composable.ts";
import { cardFeedbackStore } from "../../utils/cardFeedback.ts";
import { useCardFeedback } from "../../composables/useCardFeedback.ts";
import FeedbackRegion from "./FeedbackRegion.vue";

startEach(import.meta.url);

const store = new Map<string, string>();
const keep = (card: string, items: unknown[]) => {
  store.clear();
  store.set(cardFeedbackStore(card), JSON.stringify(items));
  Object.defineProperty(globalThis, "sessionStorage", { configurable: true, value: { getItem: (k: string) => store.get(k) ?? null, setItem: (k: string, v: string) => { store.set(k, v); }, removeItem: (k: string) => { store.delete(k); } } });
};
const DETAIL = { card: { id: 7 }, handler: { label: "Vivaldi" }, groups: [{ types: [{ type: "framing", label: "Cadrage", versions: [{ n: 1, deposits: [{ id: 5 }] }] }] }] };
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

// A card « À valider »: the decision « Validation » awaits the deposit 5, and it can go back (« Corriger »).
const OPTIONS = [{ id: "ok", label: "Valider", green: true, note: false }, { id: "fix", label: "Corriger", green: false, note: true }];
const AWAITING = { ...DETAIL, seen: 12, gate: 0, journal: [], awaited: [{ id: "validation", label: "Validation", options: OPTIONS, deposits: [{ id: 5 }] }] };
const adjust = (text = "à ajuster") => ({ artifact: 5, type: "framing", version: 1, text, mark: "adjust" });
const open = (find: (s: string) => Element | null) => find("[data-popover]")!.dispatchEvent(new Event("mouseenter"));

test("349:C1 a review that comments the piece a decision awaits offers « Envoyer et corriger » and « Envoyer seulement » once the window is open", async () => {
  keep("7", [adjust()]);
  gateway.on("GET /api/cards/7", AWAITING);
  const { find, unmount } = await mount(FeedbackRegion, { card: "7" });
  await settle();
  open(find);
  await settle();
  assert.equal(find("[data-test=card-buffer-send-back]")!.textContent!.trim(), "Envoyer et corriger");
  assert.equal(find("[data-test=card-buffer-send]")!.textContent!.trim(), "Envoyer seulement");
  assert.match(find("[data-test=review-finish-back]")!.textContent!, /Validation : Corriger/);
  unmount();
});

test("349:C2 the main send is one POST /decisions, `seen` frozen at the opening, the summary as the note, the batch (without the summary) as the comments; it empties the buffer", async () => {
  keep("7", [adjust("Trop sombre"), { ...adjust("Titre"), line: 3, mark: undefined }]);
  gateway.on("GET /api/cards/7", AWAITING);
  gateway.on("POST /api/cards/7/decisions", {});
  gateway.on("POST /api/cards/7/comments", {});
  const { find, unmount } = await mount(FeedbackRegion, { card: "7" });
  await settle();
  open(find);
  await settle();
  const summary = find(".card-review-pop textarea") as HTMLTextAreaElement;
  summary.value = "Bilan"; summary.dispatchEvent(new Event("input"));
  find("[data-test=review-finish-pop]")!.dispatchEvent(new Event("submit", { cancelable: true }));
  await settle();
  const posts = gateway.to("POST /api/cards/7/decisions");
  assert.equal(posts.length, 1);
  const body = posts[0]!.body as { decision: string; option: string; note: string; seen: number; comments: { text: string }[] };
  assert.deepEqual({ decision: body.decision, option: body.option, note: body.note, seen: body.seen }, { decision: "validation", option: "fix", note: "Bilan", seen: 12 });
  assert.deepEqual(body.comments.map((c) => c.text), ["Trop sombre", "Titre"]);
  assert.equal(gateway.to("POST /api/cards/7/comments").length, 0);
  assert.equal(store.get(cardFeedbackStore("7")), undefined);
  unmount();
});

test("349:C4 « Envoyer seulement » is one POST /comments and no decision, as before", async () => {
  keep("7", [adjust("Une question")]);
  gateway.on("GET /api/cards/7", AWAITING);
  gateway.on("POST /api/cards/7/comments", {});
  const { find, unmount } = await mount(FeedbackRegion, { card: "7" });
  await settle();
  open(find);
  await settle();
  (find("[data-test=card-buffer-send]") as HTMLButtonElement).click();
  await settle();
  assert.equal(gateway.to("POST /api/cards/7/comments").length, 1);
  assert.equal(gateway.to("POST /api/cards/7/decisions").length, 0);
  assert.equal(store.get(cardFeedbackStore("7")), undefined);
  unmount();
});

test("349:C5 a review of bare « conform » marks offers the single « Envoyer la revue »", async () => {
  keep("7", [{ ...adjust(""), mark: "conform" }]);
  gateway.on("GET /api/cards/7", AWAITING);
  const { find, unmount } = await mount(FeedbackRegion, { card: "7" });
  await settle();
  open(find);
  await settle();
  assert.equal(find("[data-test=card-buffer-send-back]"), null);
  assert.equal(find("[data-test=card-buffer-send]")!.textContent!.trim(), "Envoyer la revue");
  unmount();
});

test("« Tout vu » offers the way back too, worked out when the form is drawn", async () => {
  keep("7", [adjust()]);
  gateway.on("GET /api/cards/7", AWAITING);
  gateway.on("POST /api/cards/7/decisions", {});
  const { find, unmount } = await mount(FeedbackRegion, { card: "7", shape: "seen" });
  await settle();
  assert.equal(find("[data-test=card-buffer-send-back]")!.textContent!.trim(), "Envoyer et corriger");
  assert.equal(find("[data-test=card-seen-send]")!.textContent!.trim(), "Envoyer seulement");
  find("[data-test=card-seen-form]")!.dispatchEvent(new Event("submit", { cancelable: true }));
  await settle();
  assert.equal(gateway.to("POST /api/cards/7/decisions").length, 1);
  unmount();
});

test("349:risk1 a refusal STALE keeps the buffer, says the refusal, and « Envoyer seulement » stays", async () => {
  keep("7", [adjust()]);
  const line = { id: 9, actor_name: "Vivaldi", at: "2026-12-04T10:00:00Z", kind: "note", text: "x" };
  let reads = 0;
  gateway.on("GET /api/cards/7", () => (++reads > 1 ? { ...AWAITING, seen: 14, gate: 9, journal: [line] } : AWAITING));
  gateway.on("POST /api/cards/7/decisions", () => { throw Object.assign(new Error("stale"), { data: { code: "STALE" } }); });
  const { find, unmount } = await mount(FeedbackRegion, { card: "7" });
  await settle();
  open(find);
  await settle();
  const summary = find(".card-review-pop textarea") as HTMLTextAreaElement;
  summary.value = "Bilan"; summary.dispatchEvent(new Event("input"));
  find("[data-test=review-finish-pop]")!.dispatchEvent(new Event("submit", { cancelable: true }));
  await settle();
  assert.ok(find("[data-popover]")!.hasAttribute("data-open"), "the window stays open: the refusal and « Envoyer seulement » are in it");
  assert.equal((find(".card-review-pop textarea") as HTMLTextAreaElement).value, "Bilan", "the summary, the decision's note, is kept");
  assert.ok(find("[data-test=card-stale]"), "the refusal is said");
  assert.equal(find("[data-test=review-finish-count]")!.textContent, "1", "the buffer is kept");
  assert.ok(find("[data-test=card-buffer-send]"), "« Envoyer seulement » stays");
  unmount();
});

test("« Tout vu » follows the buffer: a bare « conform » offers one button, an adjust added then offers the way back, the adjust marked « conform » takes it back", async () => {
  keep("7", [{ ...adjust(""), mark: "conform", line: 1 }]);
  gateway.on("GET /api/cards/7", AWAITING);
  const { find, unmount } = await mount(FeedbackRegion, { card: "7", shape: "seen" });
  await settle();
  const other = await mountComposable(() => useCardFeedback(() => "7"));   // another mount on the card: the buffer is shared
  await settle();
  assert.equal(find("[data-test=card-buffer-send-back]"), null);
  other.result.add({ ...adjust(""), mark: "adjust" as const, line: 2 });
  await settle();
  assert.equal(find("[data-test=card-buffer-send-back]")!.textContent!.trim(), "Envoyer et corriger");
  other.result.add({ ...adjust(""), mark: "conform" as const, line: 2 });
  await settle();
  assert.equal(find("[data-test=card-buffer-send-back]"), null, "a review of bare « conform » marks goes back to nothing");
  assert.equal(find("[data-test=card-seen-send]")!.textContent!.trim().replace(/\s+/g, " "), "Envoyer la revue 2");
  await other.unmount(); unmount();
});

test("a refusal STALE then « Envoyer seulement » that goes through closes the window and empties the summary", async () => {
  keep("7", [adjust()]);
  const line = { id: 9, actor_name: "Vivaldi", at: "2026-12-04T10:00:00Z", kind: "note", text: "x" };
  let reads = 0;
  gateway.on("GET /api/cards/7", () => (++reads > 1 ? { ...AWAITING, seen: 14, gate: 9, journal: [line] } : AWAITING));
  gateway.on("POST /api/cards/7/decisions", () => { throw Object.assign(new Error("stale"), { data: { code: "STALE" } }); });
  gateway.on("POST /api/cards/7/comments", {});
  const { find, unmount } = await mount(FeedbackRegion, { card: "7", always: true });
  await settle();
  open(find);
  await settle();
  const summary = find(".card-review-pop textarea") as HTMLTextAreaElement;
  summary.value = "Bilan"; summary.dispatchEvent(new Event("input"));
  find("[data-test=review-finish-pop]")!.dispatchEvent(new Event("submit", { cancelable: true }));
  await settle();
  assert.ok(find("[data-test=card-stale]"));
  (find("[data-test=card-buffer-send]") as HTMLButtonElement).click();
  await settle();
  assert.equal(find("[data-popover]")!.hasAttribute("data-open"), false, "sent: the window closes");
  assert.equal((find(".card-review-pop textarea") as HTMLTextAreaElement).value, "", "the summary that went is not kept");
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
