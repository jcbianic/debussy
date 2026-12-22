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
  acts()["card.walkthrough.seen"]!();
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

// The page as the composable reads it: the bar in its scroller, the two steps, the four anchors of the first one and the end mark, each placed by `top`.
function page(tops: Record<string, number> = {}) {
  tops = { "etape-2": 2000, "etape-1-ancre-2": 400, "etape-1-ancre-3": 600, "etape-1-ancre-4": 800, ...tops };   // at rest, only the first anchor has reached the line
  const holder = document.createElement("div");
  holder.style.overflowY = "auto";
  holder.getBoundingClientRect = () => ({ top: 0 }) as DOMRect;
  const scrolled: string[] = [];
  const put = (id: string, cls = "") => {
    const el = document.createElement("section");
    el.id = id;
    el.className = cls;
    el.getBoundingClientRect = () => ({ top: tops[id || cls] ?? 0, bottom: 0, height: 0 }) as DOMRect;
    el.scrollIntoView = (() => { scrolled.push(id); }) as never;
    holder.append(el);
    return el;
  };
  put("", "card-walk__bar");
  ["etape-1", "etape-2", ...[1, 2, 3, 4].map((j) => `etape-1-ancre-${j}`)].forEach((id) => put(id));
  put("", "card-walk__end");
  document.body.append(holder);
  const watchers: { cb: (e: unknown[]) => void; seen: Element[] }[] = [];
  class Fake { seen: Element[] = []; cb: (e: unknown[]) => void; constructor(cb: (e: unknown[]) => void) { this.cb = cb; watchers.push(this); } observe(el: Element) {
    if (!this.seen.length) queueMicrotask(() => this.cb(this.seen.map((target) => ({ target, isIntersecting: false }))));   // as a browser: a first report of every target
    this.seen.push(el);
  } disconnect() { watchers.splice(watchers.indexOf(this), 1); } }
  (globalThis as Record<string, unknown>).IntersectionObserver = Fake;
  return {
    scrolled, tops,
    scroll: (y: number) => { holder.scrollTop = y; holder.dispatchEvent(new Event("scroll")); },
    /** The observer of the anchors reports: each is then placed by where it is. */
    report: () => { const w = watchers.findLast((x) => x.seen.some((e) => e.id === "etape-1-ancre-2"))!; w.cb([{ target: w.seen[0], isIntersecting: false }]); },
    end: () => { watchers.filter((x) => x.seen.some((e) => e.className === "card-walk__end")).forEach((w) => w.cb([{ isIntersecting: true }])); return watchers.some((x) => x.seen.some((e) => e.className === "card-walk__end")); },
    remove: () => { delete (globalThis as Record<string, unknown>).IntersectionObserver; holder.remove(); },
  };
}

// The first step holds four anchors: three in notes.md, one in core/tri.py.
const fourPieces = (steps = 2) => {
  const v = WALKTHROUGH.versions[0]!;
  const d = v.deposits[0]!;
  const at = (path: string, line: number) => ({ path, side: "new", line, end: line, legend: "" });
  const all = [{ ...d.steps![0]!, anchors: [at("notes.md", 1), at("notes.md", 2), at("notes.md", 1), at("core/tri.py", 4)] }, d.steps![1]!].slice(0, steps);
  gateway.on("GET /api/cards/42", detail({ groups: [{ label: "Construction", types: [{ ...WALKTHROUGH, versions: [{ ...v, deposits: [{ ...d, steps: all }] }] }] }] }));
  gateway.on("GET /api/cards/42/diff", { card: 42, branch: "card-42", files: CHANGES, sources: [SOURCE], outdated: [] });
};
const walking = async (steps = 2) => {
  fourPieces(steps);
  const m = await mountComposable(() => useCardWalkthrough(() => "42", () => "walkthrough", () => 1));
  await settle();
  return m;
};

test("624:C2 go(step, anchor) brings that anchor under the bar and signals it, in a step that is not the one read too", async () => {
  const dom = page();
  const { result, unmount } = await walking();
  result.go(0, 2);
  await settle();
  assert.deepEqual(dom.scrolled, ["etape-1-ancre-3"]);
  assert.deepEqual([result.at.value, result.anchor.value, result.flash.value], [0, 2, 2]);
  result.go(1);
  await settle();
  assert.deepEqual([result.at.value, result.anchor.value, result.flash.value], [1, 0, -1]);
  result.go(0, 1);
  await settle();
  assert.equal(dom.scrolled.at(-1), "etape-1-ancre-2", "from the second step, the first one's anchor");
  assert.deepEqual([result.at.value, result.anchor.value, result.flash.value], [0, 1, 1]);
  await unmount();
  dom.remove();
});

test("624:C3 the anchor read is the one the reading line reached", async () => {
  const dom = page({ "etape-1-ancre-2": -5 });
  const { result, unmount } = await walking();
  dom.report();
  assert.equal(result.anchor.value, 1);
  await unmount();
  dom.remove();
});

test("624:C6 the anchor gone to stays read while the page has not scrolled further, then the reading takes over", async () => {
  const dom = page({ "etape-1-ancre-2": 400, "etape-1-ancre-3": 600, "etape-1-ancre-4": 800 });
  const { result, unmount } = await walking();
  result.go(0, 3);
  dom.report();
  dom.scroll(0);
  assert.equal(result.anchor.value, 3, "a scroll to where the jump landed");
  dom.scroll(40);
  assert.equal(result.anchor.value, 0);
  await unmount();
  dom.remove();
});

test("624:C6 once the page scrolls on, the reading is taken from where the anchors are then, not from before the jump", async () => {
  const dom = page({ "etape-1-ancre-2": 400, "etape-1-ancre-3": 600, "etape-1-ancre-4": 800 });
  const { result, unmount } = await walking();
  result.go(0, 3);
  await settle();
  Object.assign(dom.tops, { "etape-1-ancre-2": -300, "etape-1-ancre-3": -100, "etape-1-ancre-4": 200 });   // the jump carried two heads past the line, and nothing told it
  dom.scroll(40);
  await settle();
  assert.equal(result.anchor.value, 2);
  await unmount();
  dom.remove();
});

test("624:C6 at the end of the page the last anchor of the last step is the one read, and not of a step before", async () => {
  const dom = page({ "etape-1-ancre-2": 400, "etape-1-ancre-3": 600, "etape-1-ancre-4": 800 });
  const two = await walking();
  assert.equal(dom.end(), true, "the steps watch the end mark");
  dom.report();
  assert.equal(two.result.anchor.value, 0, "the end mark says nothing of the anchors of the first of two steps");
  await two.unmount();
  const one = await walking(1);
  dom.report();
  dom.end();
  assert.equal(one.result.anchor.value, 3);
  await one.unmount();
  dom.remove();
});

test("624:C4 ⇧J and ⇧K walk the pieces, ⇧K going back to the head of the one scrolled into first", async () => {
  const dom = page();
  const { result, unmount } = await walking();
  acts()["card.diff.hunkNext"]!();
  acts()["card.diff.hunkNext"]!();
  assert.deepEqual(dom.scrolled, ["etape-1-ancre-2", "etape-1-ancre-3"]);
  dom.tops["etape-1-ancre-3"] = -50;
  dom.scroll(300);
  await settle();
  acts()["card.diff.hunkPrevious"]!();
  assert.equal(dom.scrolled.at(-1), "etape-1-ancre-3");
  dom.tops["etape-1-ancre-3"] = 0;
  acts()["card.diff.hunkPrevious"]!();
  assert.equal(dom.scrolled.at(-1), "etape-1-ancre-2");
  assert.equal(result.anchor.value, 1);
  await unmount();
  dom.remove();
  assert.equal(acts()["card.diff.hunkNext"], undefined, "none once the tab is shut");
});

test("624:C5 after → the first piece, still far under the why, is gone to by ⇧J and j before any is skipped; after a jump to it they move on", async () => {
  const dom = page({ "etape-1-ancre-1": 600 });
  const { unmount } = await walking();
  acts()["card.diff.hunkNext"]!();
  assert.equal(dom.scrolled.at(-1), "etape-1-ancre-1");
  acts()["card.diff.hunkNext"]!();
  assert.equal(dom.scrolled.at(-1), "etape-1-ancre-2", "a jump that could not bring it under the bar does not hold the key back");
  await unmount();
  const again = await walking();
  acts()["card.diff.next"]!();
  assert.equal(dom.scrolled.at(-1), "etape-1-ancre-1");
  await again.unmount();
  dom.remove();
});

test("624:C4 a jump is forgotten when the version read changes", async () => {
  const dom = page();
  fourPieces();
  const n = ref(1);
  const { result, unmount } = await mountComposable(() => useCardWalkthrough(() => "42", () => "walkthrough", () => n.value));
  await settle();
  result.go(0, 3);
  n.value = 2;
  await settle();
  assert.equal(result.anchor.value, 0);
  await unmount();
  dom.remove();
});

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

test("624 list(step, anchor) centres the anchor's link in the list, gives it the focus, and the anchor stays read", async () => {
  const dom = page();
  const { result, unmount } = await walking();
  const link = document.createElement("a");
  link.id = "etape-1-lien-3";
  link.href = "#etape-1-ancre-3";
  const centred: unknown[] = [];
  link.scrollIntoView = ((o: unknown) => { centred.push(o); }) as never;
  document.body.append(link);
  result.list(0, 2);
  dom.scroll(0);   // the scroll the centring itself fires
  await settle();
  assert.deepEqual(centred, [{ block: "center" }]);
  assert.equal(document.activeElement, link);
  assert.deepEqual([result.at.value, result.anchor.value], [0, 2]);
  await unmount();
  link.remove();
  dom.remove();
});

test("624 from the list, ⇧J still goes to the first piece's diff before passing it", async () => {
  const dom = page({ "etape-1-ancre-1": 700 });   // the first piece's head is still under the why
  const { result, unmount } = await walking();
  const link = document.createElement("a");
  link.id = "etape-1-lien-1";
  document.body.append(link);
  result.list(0, 0);
  await settle();
  acts()["card.diff.hunkNext"]!();
  assert.equal(dom.scrolled.at(-1), "etape-1-ancre-1");
  await unmount();
  link.remove();
  dom.remove();
});
