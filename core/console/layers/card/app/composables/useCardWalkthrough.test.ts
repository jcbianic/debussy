import { ref } from "vue";
import { test } from "node:test";
import assert from "node:assert/strict";
import { mountComposable, gateway, nuxt, settle, startEach } from "../../../../test/composable.ts";
import { CHANGES, SOURCE, WALKTHROUGH, WALKTHROUGH_OUTDATED, detail } from "../../test/fixtures.ts";
import { useCardDiff } from "./useCardDiff.ts";
import { useCardWalkthrough } from "./useCardWalkthrough.ts";

startEach(import.meta.url);

const serve = (outdated: unknown[] = []) => {
  gateway.on("GET /api/cards/42", detail({ groups: [{ label: "Construction", types: [WALKTHROUGH] }] }));
  gateway.on("GET /api/cards/42/diff", { card: 42, branch: "card-42", files: CHANGES, sources: [SOURCE], outdated });
};
const acts = () => Object.assign({}, ...(nuxt.states.get("page-acts")!.value as (() => Record<string, (() => void) | undefined>)[]).map((a) => a()));

test("457:C4 the steps come from the card read and their anchors from the diff read, in one read of each", async () => {
  serve();
  const { result, unmount } = await mountComposable(() => useCardWalkthrough(() => "42", () => "walkthrough", () => 1));
  await settle();
  assert.deepEqual(result.walk.value.steps.map((s) => s.title), ["Le tri devient stable", "Les notes"]);
  assert.equal(result.walk.value.steps[0]!.anchors[0]!.rows.length, 3);
  assert.equal(gateway.to("GET /api/cards/42/diff").length, 1);
  assert.equal(gateway.to("GET /api/cards/42").length, 1);
  await unmount();
});

test("457:C5 an anchor the diff names outdated is read as such", async () => {
  serve(WALKTHROUGH_OUTDATED);
  const { result, unmount } = await mountComposable(() => useCardWalkthrough(() => "42", () => "walkthrough", () => 1));
  await settle();
  assert.deepEqual(result.walk.value.steps.map((s) => s.outdated), [false, true]);
  await unmount();
});

test("458:C3 → scrolls the next step to the top of the screen, and there is no act at the bounds", async () => {
  serve();
  const step = document.createElement("article");
  step.id = "etape-2";
  const scrolled: unknown[] = [];
  step.scrollIntoView = ((o: unknown) => { scrolled.push(o); }) as never;
  document.body.append(step);
  const { result, unmount } = await mountComposable(() => useCardWalkthrough(() => "42", () => "walkthrough", () => 1));
  await settle();
  assert.equal(result.at.value, 0);
  assert.equal(acts()["card.walkthrough.previous"], undefined, "none on the first step");
  acts()["card.walkthrough.next"]!();
  assert.deepEqual(scrolled, [{ block: "start" }]);
  await unmount();
  step.remove();
  assert.equal(acts()["card.walkthrough.next"], undefined, "none once the tab is shut");
});

test("458:C1 the card's title comes from the card read", async () => {
  serve();
  const { result, unmount } = await mountComposable(() => useCardWalkthrough(() => "42", () => "walkthrough", () => 1));
  await settle();
  assert.equal(result.title.value, "Le tri");
  assert.equal(result.walk.value.preamble, "Le **tri** devient stable, et les notes le disent.");
  await unmount();
});

test("a context unfolds and folds back by its place, and another step starts folded", async () => {
  serve();
  const { result, unmount } = await mountComposable(() => useCardWalkthrough(() => "42", () => "walkthrough", () => 1));
  await settle();
  assert.equal(result.unfolded.value.has("0:0"), false);
  result.toggle(0, 0);
  assert.equal(result.unfolded.value.has("0:0"), true);
  assert.equal(result.unfolded.value.has("1:0"), false, "another step's context is untouched");
  result.toggle(0, 0);
  assert.equal(result.unfolded.value.has("0:0"), false);
  await unmount();
});

test("458:C6 a band unfolds by its step, anchor and place, and starts folded again when the version changes", async () => {
  serve();
  const n = ref(1);
  const { result, unmount } = await mountComposable(() => useCardWalkthrough(() => "42", () => "walkthrough", () => n.value));
  await settle();
  result.unfold(0, 1, 2);
  assert.equal(result.opened.value.has("0:1:2"), true);
  assert.equal(result.opened.value.has("1:1:2"), false, "another step's band is untouched");
  n.value = 2;
  await settle();
  assert.equal(result.opened.value.size, 0);
  await unmount();
});

const WALK = "POST /api/cards/42/walk";
const line = (kind: string, id: number) => ({ id, kind, owner: "card:42", at: "2026-11-09T09:06:00Z", actor: "director", actor_name: "Director", text: "", role: "keeps", tone: "calm", weight: "none", state: "", state_label: "", label: "", files: [], data: {} }) as never;

/** The card as the ledger says it: the steps walked grow with each walk, and its journal with a line. */
const serveWalks = () => {
  const walked: string[] = [];
  const journal: unknown[] = [];
  gateway.on("GET /api/cards/42", () => detail({ groups: [{ label: "Construction", types: [WALKTHROUGH] }], walked: [...walked], journal: [...journal] as never }));
  gateway.on("GET /api/cards/42/diff", { card: 42, branch: "card-42", files: CHANGES, sources: [SOURCE], outdated: [] });
  gateway.on(WALK, (c: { body?: unknown }) => {
    const b = c.body as { step: number; on: boolean };
    const p = ["p1", "p2"][b.step - 1]!;
    const at = walked.indexOf(p);
    if (b.on && at < 0) walked.push(p);
    if (!b.on && at >= 0) walked.splice(at, 1);
    journal.push(line("walk", journal.length + 1));
    return { entry: {} };
  });
};

test("527:C4 `mark` writes the validation on the card, and the walk reads it back validated", async () => {
  serveWalks();
  const { result, unmount } = await mountComposable(() => useCardWalkthrough(() => "42", () => "walkthrough", () => 1));
  await settle();
  assert.equal(result.walk.value.validated, 0);
  await result.mark(1, true);
  await settle();
  assert.deepEqual(gateway.to(WALK).map((c) => c.body), [{ artifact: 21, step: 2, on: true }]);
  assert.deepEqual(result.walk.value.steps.map((s) => s.validated), [false, true]);
  assert.equal(result.walk.value.validated, 1);
  await result.mark(1, false);
  await settle();
  assert.equal(result.walk.value.validated, 0);
  await unmount();
});

test("527:C4 the act of v validates the current step, and v again reopens it", async () => {
  serveWalks();
  const { result, unmount } = await mountComposable(() => useCardWalkthrough(() => "42", () => "walkthrough", () => 1));
  await settle();
  acts()["card.walkthrough.seen"]!();   // the current step is the first
  await settle();
  assert.deepEqual(gateway.to(WALK).map((c) => c.body), [{ artifact: 21, step: 1, on: true }]);
  assert.equal(result.walk.value.steps[0]!.validated, true);
  acts()["card.walkthrough.seen"]!();
  await settle();
  assert.deepEqual(gateway.to(WALK).map((c) => c.body), [{ artifact: 21, step: 1, on: true }, { artifact: 21, step: 1, on: false }]);
  await unmount();
});

test("527:C4 a validation the card refuses is said, and nothing is kept in the browser", async () => {
  serveWalks();
  gateway.on(WALK, () => { throw gateway.failure(422, "pas d'étape 9", "WALK"); });
  globalThis.localStorage.removeItem("debussy:card:42:walk-seen");
  const { result, unmount } = await mountComposable(() => useCardWalkthrough(() => "42", () => "walkthrough", () => 1));
  await settle();
  await result.mark(0, true);
  assert.notEqual(result.failure.value, "");
  assert.equal(result.walk.value.validated, 0);
  assert.equal(globalThis.localStorage.getItem("debussy:card:42:walk-seen"), null);
  await unmount();
});

test("527:C4 a validation moves the card's journal and not the diff: the diff is not read again", async () => {
  serveWalks();
  const { result, unmount } = await mountComposable(() => useCardWalkthrough(() => "42", () => "walkthrough", () => 1));
  await settle();
  await result.mark(0, true);
  await settle();
  assert.equal(gateway.to("GET /api/cards/42/diff").length, 1);
  await unmount();
});

/** The walkthrough with a first step on two files, `notes.md` then `core/tri.py`. */
const twoFiles = () => {
  const v = WALKTHROUGH.versions[0]!;
  const d = v.deposits[0]!;
  const steps = [{ ...d.steps![0]!, anchors: [{ path: "notes.md", side: "new", line: 1, end: 2, legend: "" }, { path: "core/tri.py", side: "new", line: 4, end: 5, legend: "" }] }, ...d.steps!.slice(1)];
  gateway.on("GET /api/cards/42", detail({ groups: [{ label: "Construction", types: [{ ...WALKTHROUGH, versions: [{ ...v, deposits: [{ ...d, steps }] }] }] }] }));
  gateway.on("GET /api/cards/42/diff", { card: 42, branch: "card-42", files: CHANGES, sources: [SOURCE], outdated: [] });
};

test("527:C3 j and k go to the next and the previous file of the step read, by its first anchor, and the file read follows", async () => {
  twoFiles();
  const anchors = ["etape-1-ancre-1", "etape-1-ancre-2"].map((id) => { const a = document.createElement("section"); a.id = id; document.body.append(a); return a; });
  const scrolled: string[] = [];
  anchors.forEach((a) => { a.scrollIntoView = (() => { scrolled.push(a.id); }) as never; });
  const { result, unmount } = await mountComposable(() => useCardWalkthrough(() => "42", () => "walkthrough", () => 1));
  await settle();
  assert.equal(result.file.value, 0);
  assert.equal(acts()["card.diff.previous"], undefined, "none on the first file");
  acts()["card.diff.next"]!();
  assert.deepEqual(scrolled, ["etape-1-ancre-2"]);
  result.goFile(0);
  assert.deepEqual(scrolled, ["etape-1-ancre-2", "etape-1-ancre-1"]);
  await unmount();
  anchors.forEach((a) => a.remove());
  assert.equal(acts()["card.diff.next"], undefined, "none once the tab is shut");
});

test("527:C3 the file read is that of the anchor the reading line reached", async () => {
  twoFiles();
  const els = ["etape-1", "etape-1-ancre-1", "etape-1-ancre-2"].map((id) => { const a = document.createElement("section"); a.id = id; document.body.append(a); return a; });
  const watchers: { cb: (e: unknown[]) => void; seen: Element[] }[] = [];
  class Fake { seen: Element[] = []; cb: (e: unknown[]) => void; constructor(cb: (e: unknown[]) => void) { this.cb = cb; watchers.push(this); } observe(el: Element) { this.seen.push(el); } disconnect() {} }
  (globalThis as Record<string, unknown>).IntersectionObserver = Fake;
  try {
    const { result, unmount } = await mountComposable(() => useCardWalkthrough(() => "42", () => "walkthrough", () => 1));
    await settle();
    const heads = watchers.find((w) => w.seen.some((e) => e.id === "etape-1-ancre-2"))!;
    heads.cb([{ target: els[2]!, isIntersecting: false, boundingClientRect: { top: -5 } }]);
    assert.equal(result.file.value, 1);
    await unmount();
  } finally { delete (globalThis as Record<string, unknown>).IntersectionObserver; els.forEach((a) => a.remove()); }
});

/** The margins the observers of the visit are given, the bar being `bar` (its `top` as styled, its box) inside `parent`. */
async function marginsWith(parent: { top: number; scroll: boolean } | null, bar: { top: string; at: number; height: number }) {
  const holder = document.createElement("div");
  if (parent) { holder.style.overflowY = parent.scroll ? "auto" : "visible"; holder.getBoundingClientRect = () => ({ top: parent.top }) as DOMRect; }
  const el = document.createElement("div"); el.className = "card-walk__bar"; el.style.top = bar.top;
  el.getBoundingClientRect = () => ({ top: bar.at, bottom: bar.at + bar.height, height: bar.height }) as DOMRect;
  holder.append(el); document.body.append(holder);
  const target = document.createElement("section"); target.id = "etape-1"; document.body.append(target);
  const margins: string[] = [];
  class Fake { constructor(_cb: unknown, o: { rootMargin?: string } = {}) { margins.push(o.rootMargin ?? ""); } observe() {} disconnect() {} }
  (globalThis as Record<string, unknown>).IntersectionObserver = Fake;
  try {
    serve();
    const { unmount } = await mountComposable(() => useCardWalkthrough(() => "42", () => "walkthrough", () => 1));
    await settle();
    await unmount();
    return margins;
  } finally { delete (globalThis as Record<string, unknown>).IntersectionObserver; holder.remove(); target.remove(); }
}

test("549:C10 (527:C1) the reading line is where the bar sticks, not where it is: the panel's top plus the bar's top and height", async () => {
  const panel = await marginsWith({ top: 120, scroll: true }, { top: "0px", at: 300, height: 44 });
  assert.ok(panel.length > 0 && panel.every((m) => m.startsWith("-165px ")), `panel: ${panel.join(" | ")}`);
  const page = await marginsWith(null, { top: "52px", at: 400, height: 44 });
  assert.ok(page.length > 0 && page.every((m) => m.startsWith("-97px ")), `page: ${page.join(" | ")}`);
});

test("549:C9 the last step is read when the end of the visit is on screen, not as soon as it shows", async () => {
  const els = ["etape-1", "etape-2"].map((id) => { const a = document.createElement("article"); a.id = id; document.body.append(a); return a; });
  const end = document.createElement("div"); end.className = "card-walk__end"; document.body.append(end);
  const seen: Element[][] = [];
  class Fake { list: Element[] = []; constructor() { seen.push(this.list); } observe(el: Element) { this.list.push(el); } disconnect() {} }
  (globalThis as Record<string, unknown>).IntersectionObserver = Fake;
  try {
    serve();
    const { unmount } = await mountComposable(() => useCardWalkthrough(() => "42", () => "walkthrough", () => 1));
    await settle();
    assert.ok(seen.some((l) => l.includes(end)), "the end mark is observed");
    assert.ok(seen.filter((l) => l.includes(end)).every((l) => l.length === 1), "the end observer watches the mark alone, not the last step");
    await unmount();
  } finally { delete (globalThis as Record<string, unknown>).IntersectionObserver; els.forEach((a) => a.remove()); end.remove(); }
});

test("527:C5 a comment put in the visit's queue is the Diff tab's after a remount, and one send posts them all", async () => {
  const store = new Map<string, string>();
  Object.defineProperty(globalThis, "sessionStorage", { configurable: true, value: { getItem: (k: string) => store.get(k) ?? null, setItem: (k: string, v: string) => { store.set(k, v); }, removeItem: (k: string) => { store.delete(k); } } });
  serve();
  gateway.on("POST /api/cards/42/review", { count: 2, told: "ok", why: "" });
  const mine = { path: "core/tri.py", line: 5, side: "new" as const, text: "Depuis la visite" };
  const walking = await mountComposable(() => useCardWalkthrough(() => "42", () => "walkthrough", () => 1));
  await settle();
  walking.result.enqueue(mine);
  await settle();
  await walking.unmount();
  const diff = await mountComposable(() => useCardDiff(() => "42"));
  await settle();
  assert.deepEqual(diff.result.queue.value.map((c) => c.text), ["Depuis la visite"]);
  diff.result.enqueue({ ...mine, line: 6, text: "Depuis la diff" });
  await settle();
  await diff.unmount();
  const again = await mountComposable(() => useCardWalkthrough(() => "42", () => "walkthrough", () => 1));
  await settle();
  assert.equal(again.result.queue.value.length, 2);
  assert.equal(await again.result.send(), true);
  assert.deepEqual(gateway.to("POST /api/cards/42/review").map((c) => (c.body as { text: string }[]).map((x) => x.text)), [["Depuis la visite", "Depuis la diff"]]);
  assert.deepEqual(again.result.queue.value, []);
  await again.unmount();
});
