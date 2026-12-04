// The region of a card's review buffer on the fake gateway (ADR 0104 D3): it reads the card by the key the page reads (card-<n>), reads the buffer, draws
// « Terminer la revue (n) » or the send of « Tout vu », and sends alone: one `POST /comments`, the summary first, then the items.
import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { gateway, settle, startEach } from "../../../../../test/composable.ts";
import { cardFeedbackStore } from "../../utils/cardFeedback.ts";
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
