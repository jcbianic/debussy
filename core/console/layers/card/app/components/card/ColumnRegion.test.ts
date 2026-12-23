import { defineComponent, h, Suspense } from "vue";
import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { gateway, nuxt, settle, startEach } from "../../../../../test/composable.ts";
import { detail } from "../../../test/fixtures.ts";
import Region from "./ColumnRegion.vue";

// What NuxtPage is in the console: the Suspense a region that awaits its read stands under.
const ColumnRegion = defineComponent({ props: ["card"], render() { return h(Suspense, null, { default: () => h(Region, { card: this.card }) }); } });

startEach(import.meta.url);

const placed = (id: number) => ({ card: { id, title: `Carte ${id}`, state: "review", board: "debussy" }, activity: {}, blockers: [], unblocks: [] });
const board = { board: "debussy", strays: [], splits: [], columns: [
  { id: "review", label: "En revue", count: 3, groups: [], drain: false, states: [{ state: "review", label: "En revue", start: false, fold: false, grouped: 0, end: "", total: 0, lots: {}, cards: [placed(6), placed(7), placed(8)] }] },
] };
const serve = (card: number, onBoard = "debussy") => {
  gateway.on(`GET /api/cards/${card}`, detail({ card: { ...detail().card, id: card, board: onBoard } }));
  gateway.on("GET /api/cards/board/debussy", board);
  gateway.on("GET /api/cards/awaiting", { cards: [], boards: {} });
};
const text = (el: Element | null) => el?.textContent?.replace(/\s+/g, " ").trim();

test("497:C1 the region draws the rank, the total and the column's name", async () => {
  serve(7);
  const { find, unmount } = await mount(ColumnRegion, { card: "7" });
  await settle();

  assert.equal(text(find("[data-test=card-column-place]")), "Carte 2 sur 3 · En revue");
  unmount();
});

test("a click on ‹ opens the previous card", async () => {
  serve(7);
  const { find, unmount } = await mount(ColumnRegion, { card: "7" });
  await settle();
  find("[data-test=card-column-previous]")!.dispatchEvent(new Event("click", { bubbles: true }));
  assert.deepEqual(nuxt.navigations, ["/cards/6"]);
  unmount();
});

test("the tooltips of ‹ and › name the neighbour by its number, never its place, and show the key as one (UX 115)", async () => {
  serve(7);
  const { find, unmount } = await mount(ColumnRegion, { card: "7" });
  await settle();
  const tip = (id: string) => find(`[data-test=card-column-${id}]`)!.closest("[data-kbds]")!;
  assert.equal(tip("previous").getAttribute("data-tip"), "Précédente : n° 6 · Carte 6");
  assert.equal(tip("next").getAttribute("data-tip"), "Suivante : n° 8 · Carte 8");
  assert.doesNotMatch(tip("previous").getAttribute("data-tip")!, /[({]/);
  unmount();
});

test("497:C3 on the last card › is off and goes nowhere", async () => {
  serve(8);
  const { find, unmount } = await mount(ColumnRegion, { card: "8" });
  await settle();
  const next = find("[data-test=card-column-next]")!;
  assert.equal(next.getAttribute("aria-disabled"), "true");
  next.dispatchEvent(new Event("click", { bubbles: true }));
  assert.deepEqual(nuxt.navigations, []);
  unmount();
});

test("a card with no board draws nothing", async () => {
  serve(7, "");
  const { find, unmount } = await mount(ColumnRegion, { card: "7" });
  await settle();
  assert.equal(find("[data-test=card-column]"), null);
  unmount();
});

test("the board is read once, whole, under its own key", async () => {
  serve(7);
  const { unmount } = await mount(ColumnRegion, { card: "7" });
  await settle();
  const reads = gateway.to("GET /api/cards/board/debussy");
  assert.equal(reads.length, 1);
  assert.deepEqual((reads[0] as { query?: unknown }).query ?? {}, {});
  assert.ok(nuxt.data.has("card-column-debussy"));
  unmount();
});

const acts = () => Object.assign({}, ...(nuxt.states.get("page-acts")!.value as (() => Record<string, (() => void) | undefined>)[]).map((a) => a()));

test("497:C4 a step freezes the suite before it goes", async () => {
  serve(7);
  const { find, unmount } = await mount(ColumnRegion, { card: "7" });
  await settle();
  find("[data-test=card-column-next]")!.dispatchEvent(new Event("click", { bubbles: true }));
  assert.deepEqual(nuxt.navigations, ["/cards/8"]);
  const frozen = nuxt.states.get("card-column-suite")!.value as { rows: { id: number }[] };
  assert.deepEqual(frozen.rows.map((r) => r.id), [6, 7, 8]);
  unmount();
});

test("497:C3 at the last card card.column.next has no act, and card.column.previous none at the first", async () => {
  serve(8);
  const last = await mount(ColumnRegion, { card: "8" });
  await settle();
  assert.equal(acts()["card.column.next"], undefined);
  assert.equal(typeof acts()["card.column.previous"], "function");
  last.unmount();
  serve(6);
  const first = await mount(ColumnRegion, { card: "6" });
  await settle();
  assert.equal(acts()["card.column.previous"], undefined);
  assert.equal(typeof acts()["card.column.next"], "function");
  first.unmount();
});

test("596:C1 the region does not hold its page: before its read answers it draws its place, empty", async () => {
  serve(7);
  let answer!: (b: unknown) => void;
  gateway.on("GET /api/cards/board/debussy", () => new Promise((r) => { answer = r; }));   // the gateway holds the column back
  const { find, unmount } = await mount(ColumnRegion, { card: "7" });   // it mounts at once: nothing awaits the column
  await settle();
  assert.ok(find("[data-test=card-column]"), "the group is drawn, to its width");
  assert.equal(find("[data-test=card-column-place]"), null, "with no place yet");
  answer(board);
  await settle();
  assert.equal(text(find("[data-test=card-column-place]")), "Carte 2 sur 3 · En revue", "it fills in place");
  unmount();
});

test("596:C2 a card the board puts in no column frees its reserved room once the board is read", async () => {
  serve(9);   // the board's column holds 6, 7 and 8
  const { find, unmount } = await mount(ColumnRegion, { card: "9" });
  await settle();
  assert.equal(find("[data-test=card-column]"), null);
  unmount();
});

test("596:C3 no place is drawn before what awaits is known: its order comes first in the column", async () => {
  serve(7);
  let answer!: (b: unknown) => void;
  gateway.on("GET /api/cards/awaiting", () => new Promise((r) => { answer = r; }));
  const { find, unmount } = await mount(ColumnRegion, { card: "7" });
  await settle();
  const early = find("[data-test=card-column-place]");
  answer({ cards: [{ card: { id: 8, board: "debussy", title: "Carte 8" }, word: "awaits", since: "2026-11-11T10:00:00Z", late: false, why: "" }], boards: {} });
  await settle();
  const late = text(find("[data-test=card-column-place]"));
  unmount();   // before the asserts: a failure must not leave the polls running
  assert.ok(!early, "the column alone would give a rank that then moves");
  assert.equal(late, "Carte 3 sur 3 · En revue");
});
