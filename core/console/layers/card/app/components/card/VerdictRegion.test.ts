import { defineComponent, h, Suspense } from "vue";
import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { gateway, nuxt, settle, startEach, mountComposable } from "../../../../../test/composable.ts";
import { AWAITED, GROUPS, detail } from "../../../test/fixtures.ts";
import Region from "./VerdictRegion.vue";
import { useCardVerdictBand } from "../../composables/useCardVerdict.ts";
import { useCardFeedback } from "../../composables/useCardFeedback.ts";
import { useAside } from "../../../../../app/composables/useShell.ts";
import { cardFeedbackStore } from "../../utils/cardFeedback.ts";
import { cardReviewStore } from "../../utils/cardReview.ts";

const VerdictRegion = defineComponent({ props: ["card", "tab"], emits: ["tab"], render() { return h(Suspense, null, { default: () => h(Region, { card: this.card, tab: this.tab, onTab: (t: string) => this.$emit("tab", t) }) }); } });

startEach(import.meta.url);

const answered = GROUPS.map((g) => ({ ...g, types: g.types.map((t) => ({ ...t, open: 0 })) }));
const placed = (id: number) => ({ card: { id, title: `Carte ${id}`, state: "review", board: "self" }, activity: {}, blockers: [], unblocks: [] });
const board = { board: "self", strays: [], splits: [], columns: [{ id: "review", label: "En revue", count: 3, groups: [], drain: false, states: [{ state: "review", label: "En revue", start: false, fold: false, grouped: 0, end: "", total: 0, lots: {}, cards: [placed(1), placed(2), placed(3)] }] }] };
const waits = (id: number) => ({ card: { id, board: "self", title: `carte ${id}` }, word: "awaits", since: "2026-11-11T10:00:00Z", late: false, why: "" });
const line = { id: 5, at: "2026-11-28T10:42:00Z", actor: "director:alice", actor_name: "alice", kind: "decision", text: "Verdict : Vert", card: 1, card_title: "T", board: "self", state: "", state_label: "", artifact: "", label: "", decision: "", option: "", green: false, note: "", to: 0, files: [], tone: "", role: "", weight: "", owner: "card:1" };
const serve = (more = {}) => {
  gateway.on("GET /api/cards/1", detail({ groups: answered, seen: 5, gate: 5, journal: [line], ...more }));
  gateway.on("GET /api/cards/board/self", board);
  gateway.on("GET /api/cards/awaiting", { cards: [waits(3)], boards: { self: { board: "self", total: 1, asks: 0, awaits: 1, failed: 0, verdict: 0 } } });
};
const click = (el: Element | null) => el!.dispatchEvent(new Event("click", { bubbles: true }));

test("560:C1 the region draws the band read under card-<n>, and a click sends the decision with the place the Director read", async () => {
  serve();
  gateway.on("POST /api/cards/1/decisions", {});
  const { find, unmount } = await mount(VerdictRegion, { card: "1", tab: "demo" });
  await settle();
  assert.ok(nuxt.data.has("card-1"));
  assert.ok(find("[data-test=card-decisions] [data-decision=validation]"));
  const band = await mountComposable(() => useCardVerdictBand(() => "1"));
  band.result.toggle();
  await settle();
  band.result.unfold();
  await settle();
  await band.unmount();
  click(find("[data-test=card-option-validation-ok]"));
  await settle();
  assert.deepEqual(gateway.to("POST /api/cards/1/decisions").at(-1)!.body, { decision: "validation", option: "ok", note: "", seen: 5 });
  unmount();
});

test("the band says the diff was not read when a source of it is missing, and only then (UX 33)", async () => {
  serve();
  const source = { repository: "app", missing: "head", missing_from: "default", pull: 464, pull_url: "u", pulls: [] };
  gateway.on("GET /api/cards/1/diff", { card: 1, branch: "", files: [], sources: [source] });
  const { find, unmount } = await mount(VerdictRegion, { card: "1", tab: "demo" });
  await settle();
  assert.ok(find("[data-test=card-decision-unread]"));
  unmount();
  nuxt.data.clear();
  gateway.on("GET /api/cards/1/diff", { card: 1, branch: "x", files: [], sources: [{ ...source, missing: "" }] });
  const read = await mount(VerdictRegion, { card: "1", tab: "demo" });
  await settle();
  assert.equal(!!read.find("[data-test=card-decision-unread]"), false);
  read.unmount();
});

test("596:V1 the band is drawn while the column is still being read", async () => {
  serve();
  gateway.on("GET /api/cards/board/self", () => new Promise(() => {}));   // the column never answers
  gateway.on("GET /api/cards/awaiting", () => new Promise(() => {}));
  const { find, unmount } = await mount(VerdictRegion, { card: "1", tab: "demo" });
  await settle();
  assert.ok(find("[data-test=card-decisions] [data-decision=validation]"));
  unmount();
});

test("once the decision is taken the region leads to the first card that waits in the column read before the verdict", async () => {
  serve();
  gateway.on("POST /api/cards/1/decisions", {});
  const { find, unmount } = await mount(VerdictRegion, { card: "1", tab: "demo" });
  await settle();
  click(find("[data-test=card-option-validation-ok]"));
  await settle();
  assert.deepEqual(nuxt.navigations, ["/cards/3"]);
  unmount();
});

test("a verdict answered once its card's page was left leads nowhere: the reader stays where they went", async () => {
  serve();
  let answer!: () => void;
  gateway.on("POST /api/cards/1/decisions", () => new Promise((done) => { answer = () => done({}); }));
  nuxt.route.path = "/cards/1";
  const { find, unmount } = await mount(VerdictRegion, { card: "1", tab: "demo" });
  await settle();
  click(find("[data-test=card-option-validation-ok]"));
  await settle();
  nuxt.route.path = "/";
  unmount();
  answer();
  await settle();
  assert.deepEqual(nuxt.navigations, []);
});

test("after a STALE refusal the notice shows above the band and a second decision passes", async () => {
  serve();
  gateway.on("POST /api/cards/1/decisions", () => { throw gateway.failure(409, "alice a décidé", "STALE"); });
  const { find, unmount } = await mount(VerdictRegion, { card: "1", tab: "demo" });
  await settle();
  click(find("[data-test=card-option-validation-ok]"));
  await settle();
  assert.ok(find("[data-test=card-stale]"), "the notice is drawn with the decision");
  assert.deepEqual(nuxt.navigations, [], "nothing leads away after a refusal");
  gateway.on("POST /api/cards/1/decisions", {});
  click(find("[data-test=card-option-validation-ok]"));
  await settle();
  assert.equal(gateway.to("POST /api/cards/1/decisions").length, 2);
  unmount();
});

test("a verdict that does not wait draws nothing", async () => {
  serve({ awaited: [] });
  const { find, unmount } = await mount(VerdictRegion, { card: "1", tab: "demo" });
  await settle();
  assert.equal(find("[data-test=card-decisions]"), null);
  unmount();
});

test("useCardVerdictBand(card).unfold() unfolds the band the page folded, and says whether it waits", async () => {
  serve({ awaited: [AWAITED] });
  const { find, unmount } = await mount(VerdictRegion, { card: "1", tab: "demo" });
  await settle();
  const band = await mountComposable(() => useCardVerdictBand(() => "1"));
  await settle();
  assert.equal(band.result.waits.value, true);
  assert.equal(band.result.shown.value, true);
  band.result.toggle();
  await settle();
  assert.equal(find("[data-test=card-decisions]")!.getAttribute("data-open"), "false");
  band.result.unfold();
  await settle();
  assert.equal(find("[data-test=card-decisions]")!.getAttribute("data-open"), "true");
  await band.unmount();
  unmount();
});

test("the consequences are the viewer's and « Ouvrir » shows when the tab open is not the piece the decision is taken on", async () => {
  serve();
  const { find, set, unmount } = await mount(VerdictRegion, { card: "1", tab: "framing" });
  await settle();
  assert.equal(find("[data-test=card-consequences]"), null);
  click(find("[data-test=card-consequences-toggle]"));
  await settle();
  assert.ok(find("[data-test=card-consequences]"));
  assert.ok(find("[data-test=card-decision-open]"));
  await set({ tab: "demo" });
  assert.equal(find("[data-test=card-decision-open]"), null);
  unmount();
});

test("« Ouvrir » asks the page for the piece", async () => {
  serve();
  const { find, emitted, unmount } = await mount(VerdictRegion, { card: "1", tab: "framing" });
  await settle();
  click(find("[data-test=card-decision-open]"));
  assert.deepEqual(emitted.tab?.at(-1), ["demo"]);
  unmount();
});

const store = new Map<string, string>();
/** A review buffer kept for the fixture card: one comment on the capture the decision awaits (the artifact 8 of the fixture's groups). */
const reviewed = (...texts: string[]) => {
  store.clear();
  store.set(cardFeedbackStore("1"), JSON.stringify(texts.map((text) => ({ artifact: 8, type: "demo", version: 1, text }))));
  Object.defineProperty(globalThis, "sessionStorage", { configurable: true, value: { getItem: (k: string) => store.get(k) ?? null, setItem: (k: string, v: string) => { store.set(k, v); }, removeItem: (k: string) => { store.delete(k); } } });
};
const unreviewed = () => reviewed();   // a storage that works, as the browser's does: a stand-in that keeps nothing would leave the next files of the run without one

test("560:C2 with a comment waiting in the review the band announces it once, and its link asks the rail for the review", async () => {
  reviewed("Trop sombre");
  serve();
  const { find, unmount } = await mount(VerdictRegion, { card: "1", tab: "demo" });
  await settle();
  assert.equal(find("[data-test=card-carried]")!.textContent!.trim(), "1 commentaire partira avec votre verdict.");
  click(find("[data-test=card-carried-pieces]"));
  assert.equal(useAside().show.value?.name, "card-rail-feedback");
  unmount();
});

test("560:C3 « Corriger » on an empty note sends the decision with the comment, empties the buffer and the storage", async () => {
  reviewed("Trop sombre");
  serve();
  gateway.on("POST /api/cards/1/decisions", {});
  const { find, unmount } = await mount(VerdictRegion, { card: "1", tab: "demo" });
  await settle();
  click(find("[data-test=card-option-validation-fix]"));
  await settle();
  assert.deepEqual(gateway.to("POST /api/cards/1/decisions").at(-1)!.body, { decision: "validation", option: "fix", note: "", seen: 0, comments: [{ artifact: 8, text: "Trop sombre" }] });
  assert.equal(store.get(cardFeedbackStore("1")), undefined, "the buffer, and what the browser kept of it, are empty");
  unmount();
});

test("560:C4 « Validé » carries the comments too: every option does", async () => {
  reviewed("Une question", "Autre");
  serve();
  gateway.on("POST /api/cards/1/decisions", {});
  const { find, unmount } = await mount(VerdictRegion, { card: "1", tab: "demo" });
  await settle();
  click(find("[data-test=card-option-validation-ok]"));
  await settle();
  const body = gateway.to("POST /api/cards/1/decisions").at(-1)!.body as { option: string; comments: unknown[] };
  assert.deepEqual([body.option, body.comments.length], ["ok", 2]);
  assert.equal(store.get(cardFeedbackStore("1")), undefined);
  unmount();
});

test("560:C3 the files of a comment go with the decision in base64, as the comments route takes them (349:C2)", async () => {
  reviewed();
  serve();
  gateway.on("POST /api/cards/1/decisions", {});
  const { find, unmount } = await mount(VerdictRegion, { card: "1", tab: "demo" });
  const buffer = await mountComposable(() => useCardFeedback(() => "1"));
  await settle();
  buffer.result.add({ artifact: 8, type: "demo", version: 1, text: "voir joint", files: [new File(["abc"], "a.txt", { type: "text/plain" })] });
  click(find("[data-test=card-option-validation-ok]"));
  await settle();
  const body = gateway.to("POST /api/cards/1/decisions").at(-1)!.body as { comments: { files: { name: string; data: string }[] }[] };
  assert.deepEqual([body.comments[0]!.files[0]!.name, body.comments[0]!.files[0]!.data], ["a.txt", "YWJj"]);
  await buffer.unmount();
  unmount();
});

test("560:C3 a refusal, STALE or not, keeps the whole buffer", async () => {
  reviewed("Trop sombre");
  serve();
  gateway.on("POST /api/cards/1/decisions", () => { throw gateway.failure(422, "refusé"); });
  const { find, unmount } = await mount(VerdictRegion, { card: "1", tab: "demo" });
  await settle();
  click(find("[data-test=card-option-validation-fix]"));
  await settle();
  assert.match(find("[data-test=card-decisions]")!.textContent!, /refusé/);
  assert.ok(store.get(cardFeedbackStore("1")), "the buffer is kept");
  gateway.on("POST /api/cards/1/decisions", () => { throw gateway.failure(409, "alice a décidé", "STALE"); });
  click(find("[data-test=card-option-validation-fix]"));
  await settle();
  assert.ok(find("[data-test=card-stale]"));
  assert.ok(store.get(cardFeedbackStore("1")), "kept after a STALE too");
  unmount();
});

test("560: nothing waiting in the review, the decision goes as before, without comments", async () => {
  unreviewed();
  serve();
  gateway.on("POST /api/cards/1/decisions", {});
  const { find, unmount } = await mount(VerdictRegion, { card: "1", tab: "demo" });
  await settle();
  assert.equal(find("[data-test=card-carried]"), null);
  click(find("[data-test=card-option-validation-ok]"));
  await settle();
  assert.deepEqual(gateway.to("POST /api/cards/1/decisions").at(-1)!.body, { decision: "validation", option: "ok", note: "", seen: 0 });
  unmount();
});

test("560: `go` unfolds and comes to the band the region draws, and leads to the card's page when none is drawn", async () => {
  unreviewed();
  serve({ awaited: [AWAITED] });
  const lone = await mountComposable(() => useCardVerdictBand(() => "1"));
  await settle();
  await lone.result.go();
  assert.deepEqual(nuxt.navigations, ["/cards/1"], "no band is drawn here: it is on the card's page");
  await lone.unmount();
  const { find, unmount } = await mount(VerdictRegion, { card: "1", tab: "demo" });
  await settle();
  const band = await mountComposable(() => useCardVerdictBand(() => "1"));
  band.result.toggle();
  await settle();
  useAside().open.value = true;
  await band.result.go();
  await settle();
  assert.equal(find("[data-test=card-decisions]")!.getAttribute("data-open"), "true");
  assert.equal(useAside().open.value, false, "the rail's panel is closed");
  assert.deepEqual(nuxt.navigations, ["/cards/1"], "and this time nothing leaves the page");
  await band.unmount();
  unmount();
});

/** The diff's queue kept for the fixture card (and the pieces' buffer too when `pieces` says): what `useCardReview` reads back once mounted. */
const diffed = (n: number, ...pieces: string[]) => {
  reviewed(...pieces);
  store.set(cardReviewStore("1"), JSON.stringify(Array.from({ length: n }, (_, i) => ({ path: "core/tri.py", line: i + 1, side: "new", text: `ligne ${i + 1}` }))));
};

test("560:C5 the band says what goes on the diff, and its link opens the Diff", async () => {
  diffed(1, "Trop sombre", "Autre");
  serve();
  const { find, emitted, unmount } = await mount(VerdictRegion, { card: "1", tab: "demo" });
  await settle();
  assert.equal(find("[data-test=card-carried]")!.textContent!.replace(/\s+/g, " ").trim(), "Partent avec votre verdict : 2 sur les pièces · 1 sur le diff");
  click(find("[data-test=card-carried-diff]"));
  assert.deepEqual(emitted.tab?.at(-1), ["diff"]);
  unmount();
});

test("560:C5 « Corriger » sends the diff's comments with the decision, and the queue, with its storage, empties", async () => {
  diffed(2);
  serve();
  gateway.on("POST /api/cards/1/decisions", {});
  const { find, unmount } = await mount(VerdictRegion, { card: "1", tab: "demo" });
  await settle();
  click(find("[data-test=card-option-validation-fix]"));
  await settle();
  const body = gateway.to("POST /api/cards/1/decisions").at(-1)!.body as { review: { line: number }[]; comments?: unknown };
  assert.deepEqual(body.review.map((c) => c.line), [1, 2]);
  assert.equal(body.comments, undefined);
  assert.equal(store.get(cardReviewStore("1")), undefined);
  unmount();
});

test("560:C5 a refusal naming a comment of the diff says it in the band and keeps both queues", async () => {
  diffed(1, "Trop sombre");
  serve();
  gateway.on("POST /api/cards/1/decisions", () => { throw gateway.failure(422, "commentaire 1 : la ligne 9 n'est pas dans le diff", "DIFF_LINE"); });
  const { find, unmount } = await mount(VerdictRegion, { card: "1", tab: "demo" });
  await settle();
  click(find("[data-test=card-option-validation-fix]"));
  await settle();
  assert.match(find("[data-test=card-decisions]")!.textContent!, /commentaire 1 : la ligne 9/);
  assert.ok(store.get(cardReviewStore("1")) && store.get(cardFeedbackStore("1")), "both queues are kept");
  unmount();
});
