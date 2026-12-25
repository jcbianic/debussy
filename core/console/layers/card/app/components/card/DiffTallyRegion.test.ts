import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { gateway, mountComposable, settle, startEach, tick } from "../../../../../test/composable.ts";
import { CHANGES, SOURCE } from "../../../test/fixtures.ts";
import { useCardDiffSeen } from "../../composables/useCardDiffSeen.ts";
import DiffRegion from "./DiffRegion.vue";
import DiffTallyRegion from "./DiffTallyRegion.vue";

startEach(import.meta.url);

const card = () => ({ card: { id: 42 }, awaited: [], groups: [], activity: { word: "run", active: true, cost_usd: 1, paused_since: null }, journal: [] });
const serve = (sources: unknown[] = [SOURCE]) => {
  gateway.on("GET /api/cards/42", card());
  gateway.on("GET /api/cards/42/diff", { card: 42, branch: "card-42", files: CHANGES, sources });
};

test("it shows the number of files of the diff", async () => {
  serve();
  const { find, unmount } = await mount(DiffTallyRegion, { card: "42" });
  await settle();
  assert.equal(find("[data-test=card-diff-tally]")!.textContent!.trim(), "2");
  unmount();
});

test("until the diff is read a dash holds its place, so that the bar does not move; a card with no code, or a read that fails, has none", async () => {
  serve();
  let answer!: () => void;
  gateway.on("GET /api/cards/42/diff", () => new Promise((ok) => { answer = () => ok({ card: 42, branch: "card-42", files: CHANGES, sources: [SOURCE] }); }));
  const { find, unmount } = await mount(DiffTallyRegion, { card: "42" });
  await settle();
  assert.equal(find("[data-test=card-diff-tally]")!.textContent!.trim(), "–");
  answer();
  await settle();
  assert.equal(find("[data-test=card-diff-tally]")!.textContent!.trim(), "2");
  unmount();
  gateway.on("GET /api/cards/43", { ...card(), codes: false });
  const none = await mount(DiffTallyRegion, { card: "43" });
  await settle();
  assert.equal(!!none.find("[data-test=card-diff-tally]"), false);
  none.unmount();
  gateway.on("GET /api/cards/44", card());
  gateway.on("GET /api/cards/44/diff", () => { throw gateway.failure(409, "pas de branche"); });
  const failed = await mount(DiffTallyRegion, { card: "44" });
  await settle();
  assert.equal(!!failed.find("[data-test=card-diff-tally]"), false);
  failed.unmount();
});

test("a diff that does not read counts nothing: a dash, never a zero (UX 33)", async () => {
  serve([{ ...SOURCE, missing: "head", missing_from: "default", pull: 464, pull_url: "https://github.com/acme/app/pull/464" }]);
  gateway.on("GET /api/cards/42/diff", { card: 42, branch: "", files: [], sources: [{ ...SOURCE, missing: "head", missing_from: "default", pull: 464, pull_url: "u" }] });
  const { find, unmount } = await mount(DiffTallyRegion, { card: "42" });
  await settle();
  assert.equal(find("[data-test=card-diff-tally]")!.textContent!.trim(), "—");
  assert.equal(!!find("[data-test=card-diff-seen-all]"), false);
  unmount();
});

test("it warns with the number of repositories that have no base, and nothing at none", async () => {
  serve([{ ...SOURCE, missing: "base" }, { ...SOURCE, missing: "clone" }]);
  const { find, unmount } = await mount(DiffTallyRegion, { card: "42" });
  await settle();
  const warn = find("[data-test=card-course-diff-warn]")!;
  assert.equal(warn.textContent, "2");
  assert.match(warn.getAttribute("aria-label")!, /2 dépôts sans base/);
  unmount();
});

test("no warning when every repository has its base", async () => {
  serve();
  const { find, unmount } = await mount(DiffTallyRegion, { card: "42" });
  await settle();
  assert.equal(!!find("[data-test=card-course-diff-warn]"), false);
  unmount();
});

test("mounted with the tab's region, the two read the diff once", async () => {
  serve();
  const [tab, tally] = await Promise.all([mount(DiffRegion, { card: "42" }), mount(DiffTallyRegion, { card: "42" })]);
  await settle();
  assert.equal(gateway.to("GET /api/cards/42/diff").length, 1);
  assert.equal(tally.find("[data-test=card-diff-tally]")!.textContent!.trim(), "2");
  tally.unmount();
  tab.unmount();
});

test("it holds nothing to press: it lives in a tab's button", async () => {
  serve([{ ...SOURCE, missing: "base" }]);
  const { find, unmount } = await mount(DiffTallyRegion, { card: "42" });
  await settle();
  assert.equal(!!find("button, a"), false);
  unmount();
});

const reset = () => globalThis.localStorage.removeItem("debussy:card:42:diff-seen");
const tally = (find: (s: string) => Element | null) => find("[data-test=card-diff-tally]")!.textContent!.trim();

test("332:C7 the count is `2` when nothing is seen, `1/2` once a file is, then `2/2` with the icon and the words « Tout vu », not a colour alone", async () => {
  reset();
  serve();
  const { find, unmount } = await mount(DiffTallyRegion, { card: "42" });
  const seen = await mountComposable(() => useCardDiffSeen(() => "42"));
  await settle();
  assert.equal(tally(find), "2");
  assert.equal(!!find("[data-test=card-diff-seen-all]"), false);
  seen.result.mark(CHANGES[0]!, true);
  await settle();
  assert.equal(tally(find), "1/2");
  assert.equal(!!find("[data-test=card-diff-seen-all]"), false);
  seen.result.mark(CHANGES[1]!, true);
  await settle();
  assert.equal(tally(find), "2/2");
  const all = find("[data-test=card-diff-seen-all]")!;
  assert.match(all.textContent!, /Tout vu/, "the words are there, not only a class");
  assert.equal(all.querySelector("[data-icon]")!.getAttribute("data-icon"), "i-lucide-check", "and an icon");
  assert.equal(all.getAttribute("aria-label"), "tous les fichiers vus");
  seen.result.mark(CHANGES[1]!, false);
  await settle();
  assert.equal(!!find("[data-test=card-diff-seen-all]"), false, "taken back, the tick goes");
  await seen.unmount();
  unmount();
  reset();
});

test("332:C7 a run that ends reads the diff again, and a file whose lines changed is no longer seen, so the tick goes", async () => {
  reset();
  let now = { ...card(), activity: { ...card().activity, active: true } };
  gateway.on("GET /api/cards/42", () => now);
  let files = CHANGES;
  gateway.on("GET /api/cards/42/diff", () => ({ card: 42, branch: "card-42", files, sources: [SOURCE] }));
  const { find, unmount } = await mount(DiffTallyRegion, { card: "42" });
  const seen = await mountComposable(() => useCardDiffSeen(() => "42"));
  await settle();
  seen.result.mark(CHANGES[0]!, true);
  seen.result.mark(CHANGES[1]!, true);
  await settle();
  assert.equal(!!find("[data-test=card-diff-seen-all]"), true);
  const reads = () => gateway.to("GET /api/cards/42/diff").length;
  assert.equal(reads(), 1);
  files = [{ ...CHANGES[0]!, added: 5 }, CHANGES[1]!];
  now = { ...now, activity: { ...now.activity, active: false } };
  await tick(2000);
  assert.equal(reads(), 2, "active went from true to false");
  assert.equal(tally(find), "1/2");
  assert.equal(!!find("[data-test=card-diff-seen-all]"), false);
  await seen.unmount();
  unmount();
  reset();
});

test("332:C7 a cost that changes, or a run that starts, reads nothing; neither does a tick", async () => {
  reset();
  let now = { ...card(), activity: { ...card().activity, active: false } };
  gateway.on("GET /api/cards/42", () => now);
  gateway.on("GET /api/cards/42/diff", { card: 42, branch: "card-42", files: CHANGES, sources: [SOURCE] });
  const { unmount } = await mount(DiffTallyRegion, { card: "42" });
  await settle();
  const reads = () => gateway.to("GET /api/cards/42/diff").length;
  now = { ...now, activity: { ...now.activity, cost_usd: 2 }, journal: [{}] as never[] };
  await tick(2000);
  now = { ...now, activity: { ...now.activity, active: true } };
  await tick(2000);
  await tick(2000);
  assert.equal(reads(), 1);
  unmount();
});
