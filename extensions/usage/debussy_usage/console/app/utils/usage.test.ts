import { mock, test } from "node:test";
import assert from "node:assert/strict";
import "../../../../../../core/console/test/window.mjs";
import { GAP_MS, MAX_UP, usageActive, usageBatch, usageBlocks, usageClick, usageCommandId, usageDecile, usageDepth, usageFoldSeen, usageLang, usageMerger, usageRail, usageWidth, usageWindows, usageWord, type UsageEvent } from "./usage.ts";

const html = (markup: string) => { document.body.innerHTML = markup; return document.body; };
const at = (selector: string) => document.querySelector(selector)!;

test("a click keeps the nearest literal data-test of the element, its own first, then an ancestor's", () => {
  html('<div data-test="card-tile"><button data-test="pause"><span id="icon">x</span></button><a id="plain" href="/x">go</a></div>');
  assert.deepEqual(usageClick(at("#icon"), "cards-id"), { type: "click", page: "cards-id", el: "pause", up: ["card-tile"], role: "button" });
  assert.deepEqual(usageClick(at("#plain"), "index"), { type: "click", page: "index", el: "card-tile", role: "link" });
});

test("a click outside any interactive element gives nothing, and one with no data-test gives el null", () => {
  html('<p id="text">hello</p><button id="bare" aria-label="secret">label</button>');
  assert.equal(usageClick(at("#text"), "index"), null);
  assert.equal(usageClick(null, "index"), null);
  assert.deepEqual(usageClick(at("#bare"), "index"), { type: "click", page: "index", el: null, role: "button" });
});

test("the role comes from the role attribute, else the tag", () => {
  html('<div role="tab" id="a"></div><textarea id="b"></textarea><input id="c" type="checkbox"><input id="d" type="text"><div id="e" role="switch"></div>');
  assert.deepEqual(["#a", "#b", "#c", "#d", "#e"].map((s) => usageClick(at(s), "p")!.role), ["tab", "field", "checkbox", "field", "switch"]);
});

test("a click event has exactly the keys type, page, el and role, and reads no label, text nor coordinate", () => {
  html('<button id="b" aria-label="Pause the card" data-test="pause">Pause</button>');
  const click = usageClick(at("#b"), "cards-id")!;
  assert.deepEqual(Object.keys(click).sort(), ["el", "page", "role", "type"]);
  assert.ok(!JSON.stringify(click).includes("Pause"));
});

test("a click says the names above its nearest one, the nearest first and four at most, so that a name built from an id gives way", () => {
  html('<nav data-test="sidebar"><a id="link" data-test="nav-k3x9ab" href="/x">board</a></nav>');
  assert.deepEqual(usageClick(at("#link"), "index"), { type: "click", page: "index", el: "nav-k3x9ab", up: ["sidebar"], role: "link" });
  html(`${[6, 5, 4, 3, 2, 1].map((n) => `<div data-test="d${n}">`).join("")}<button id="deep" data-test="own">x</button>${"</div>".repeat(6)}`);
  assert.deepEqual(usageClick(at("#deep"), "index")!.up, ["d1", "d2", "d3", "d4"]);
  assert.equal(MAX_UP, 4);
});

test("two clicks on one element within 300 ms are one; another element or a later click are not", () => {
  const merged = usageMerger();
  const a = {}, b = {};
  assert.equal(merged(a, 1000), false);
  assert.equal(merged(a, 1200), true);
  assert.equal(merged(b, 1250), false);
  assert.equal(merged(b, 1550), false);
});

test("a command that goes to a route with a parameter keeps the route's name, others keep their id", () => {
  const router = (path: string) => (path.startsWith("/boards/") ? { name: "boards-id", params: { id: "k3x9ab" } } : { name: "home", params: {} });
  assert.equal(usageCommandId("go.boards.k3x9ab", router), "go.boards-id");
  assert.equal(usageCommandId("go.home", router), "go.home");
  assert.equal(usageCommandId("card.pause", () => assert.fail("nothing to resolve")), "card.pause");
  assert.equal(usageCommandId("go.nowhere", () => null), "go.nowhere");
});

test("the active time sums the gaps between gestures, each bounded to 60 s", () => {
  const a = usageActive();
  a.gesture(1000, true);
  a.gesture(4000, true);
  a.gesture(4000 + 10 * GAP_MS, true);
  assert.equal(a.take(), 3000 + GAP_MS);
  assert.equal(a.take(), 0);
});

test("the gesture that ends a visit starts the next one: the time from arriving to the first gesture is the new page's", () => {
  const a = usageActive();
  a.gesture(0, true);
  a.gesture(2000, true);   // the click that leaves the page
  assert.equal(a.take(), 2000);
  a.gesture(9000, true);   // the first gesture on the page arrived at
  assert.equal(a.take(), 7000);
});

test("the time while the tab is hidden counts for nothing, and a first gesture only starts the count", () => {
  const a = usageActive();
  a.gesture(0, true);
  a.hidden();
  a.gesture(30_000, true);
  assert.equal(a.take(), 0);
  a.hidden();
  a.gesture(0, true);
  a.gesture(10_000, false);
  a.gesture(20_000, true);
  assert.equal(a.take(), 0);
});

test("the context: the width by the shell's thresholds, the rail by the page's marks, the language of the page", () => {
  assert.deepEqual([900, 901, 1100, 1101].map(usageWidth), ["narrow", "medium", "medium", "wide"]);
  assert.equal(usageRail(html("<main></main>")), "none");
  assert.equal(usageRail(html('<div class="page" data-rail=""></div>')), "open");
  assert.equal(usageRail(html('<div class="page" data-rail="" data-folded="true"></div>')), "folded");
  assert.equal(usageRail(html('<div class="page" data-rail="" data-folded="true" data-squeezed="true"></div>')), "squeezed", "the page folds it, whatever the Director chose");
  assert.equal(usageLang({ lang: "fr-FR" }), "fr");
  assert.equal(usageLang({ lang: "" }), "xx");
  assert.equal(usageWord("cards-id"), "cards-id");
  assert.equal(usageWord("Cards_1"), "other");
  assert.equal(usageWord(undefined), "other");
});

const click = (el: string): UsageEvent => ({ type: "click", page: "index", el, role: "button" });
const LIMITS = { batch_events: 10, batch_bytes: 1000 };

function batched(limits = LIMITS, answer: () => Promise<unknown> = async () => undefined) {
  const sent: { events: UsageEvent[]; keepalive: boolean }[] = [];
  const batch = usageBatch(async (body, keepalive) => { sent.push({ ...JSON.parse(body), keepalive }); return answer(); }, limits);
  return { batch, sent };
}

test("a batch leaves at half of the events limit, and at half of the bytes limit", () => {
  const { batch, sent } = batched();
  for (let i = 0; i < 4; i++) batch.add(click("a"));
  assert.equal(sent.length, 0);
  batch.add(click("a"));
  assert.deepEqual(sent.map((s) => s.events.length), [5]);
  const big = batched({ batch_events: 100, batch_bytes: 400 });
  big.batch.add(click("a".repeat(100)));
  assert.equal(big.sent.length, 0);
  big.batch.add(click("a".repeat(100)));
  assert.equal(big.sent.length, 1);
});

test("a batch that is not empty leaves after 30 s, and an empty one sends nothing", () => {
  mock.timers.enable({ apis: ["setTimeout"] });
  try {
    const { batch, sent } = batched();
    batch.add(click("a"));
    mock.timers.tick(29_999);
    assert.equal(sent.length, 0);
    mock.timers.tick(1);
    assert.equal(sent.length, 1);
    batch.flush(true);
    mock.timers.tick(60_000);
    assert.equal(sent.length, 1);
  } finally { mock.timers.reset(); }
});

test("at the page's end the batch leaves kept alive", () => {
  const { batch, sent } = batched();
  batch.add(click("a"));
  batch.flush(true);
  assert.deepEqual(sent.map((s) => s.keepalive), [true]);
});

test("a 404 stops the collection for the page's life, any other refusal only drops the batch", async () => {
  const gone = batched(LIMITS, async () => { throw Object.assign(new Error("gone"), { status: 404 }); });
  gone.batch.add(click("a"));
  gone.batch.flush();
  await new Promise((r) => setImmediate(r));
  assert.equal(gone.batch.stopped, true);
  gone.batch.add(click("b"));
  gone.batch.flush();
  assert.equal(gone.sent.length, 1);
  const bad = batched(LIMITS, async () => { throw Object.assign(new Error("bad"), { status: 422 }); });
  bad.batch.add(click("a"));
  bad.batch.flush();
  await new Promise((r) => setImmediate(r));
  assert.equal(bad.batch.stopped, false);
});

test("the depth is the decile of the content the viewport has reached; a page that does not scroll is 10", () => {
  assert.equal(usageDecile(0, 800, 800), 10);
  assert.equal(usageDecile(0, 500, 800), 10);
  assert.equal(usageDecile(0, 4000, 800), 2);      // 800/4000
  assert.equal(usageDecile(1600, 4000, 800), 6);   // 2400/4000
  assert.equal(usageDecile(3200, 4000, 800), 10);
  assert.equal(usageDecile(0, 0, 0), 10);
  const depth = usageDepth();
  depth.see(0, 4000, 800);
  depth.see(1600, 4000, 800);
  depth.see(400, 4000, 800);   // back up: the maximum stays
  assert.equal(depth.take(), 6);
  assert.equal(depth.take(), 0, "a visit ends with its count");
});

test("a fold counts as seen for a range of 1 s or more only, and a fold present but never seen is sent at 0", () => {
  const blocks = usageBlocks();
  blocks.present("card-rail-cost");
  blocks.present("card-rail-targets");
  blocks.present("card-rail-brief");
  blocks.seen("card-rail-cost", true, 1000);
  blocks.seen("card-rail-cost", false, 3500);   // 2500
  blocks.seen("card-rail-targets", true, 4000);
  blocks.seen("card-rail-targets", false, 4999);   // 999: not enough
  blocks.seen("card-rail-brief", true, 5000);
  blocks.seen("card-rail-brief", true, 5200);   // still the same range
  assert.deepEqual(blocks.take(7000), { "card-rail-cost": 2500, "card-rail-targets": 0, "card-rail-brief": 2000 });
  assert.deepEqual(blocks.take(8000), {}, "a visit ends with its count");
});

test("a fold forgotten is not listed, unless it was seen or is being seen", () => {
  const blocks = usageBlocks();
  for (const name of ["board-rail-team", "board-rail-posts", "board-rail-steward"]) blocks.present(name);
  blocks.seen("board-rail-posts", true, 0);
  blocks.seen("board-rail-posts", false, 2000);
  blocks.seen("board-rail-steward", true, 3000);
  for (const name of ["board-rail-team", "board-rail-posts", "board-rail-steward", "unknown"]) blocks.forget(name);
  assert.deepEqual(blocks.take(5000), { "board-rail-posts": 2000, "board-rail-steward": 2000 });
});

test("ranges add up, a name that is no word is not kept, and at most 50 names are sent, the longest seen first", () => {
  const blocks = usageBlocks();
  blocks.present("a");
  blocks.seen("a", true, 0); blocks.seen("a", false, 1500); blocks.seen("a", true, 2000); blocks.seen("a", false, 3000);
  blocks.present("Not a word");
  for (let i = 0; i < 55; i++) blocks.present(`b${i}`);
  blocks.seen("b54", true, 0); blocks.seen("b54", false, 9000);
  const out = blocks.take(10_000);
  assert.equal(out.a, 2500);
  assert.equal(out["Not a word"], undefined);
  assert.equal(Object.keys(out).length, 50);
  assert.equal(out.b54, 9000);
});

test("a fold is seen when half of itself shows, or half of the viewport for one taller than the screen; closed, or the tab hidden, never", () => {
  const rect = (height: number) => ({ height });
  assert.equal(usageFoldSeen({ intersectionRatio: 0.5, intersectionRect: rect(100), rootBounds: { height: 800 } }, true, true), true);
  assert.equal(usageFoldSeen({ intersectionRatio: 0.49, intersectionRect: rect(100), rootBounds: { height: 800 } }, true, true), false);
  assert.equal(usageFoldSeen({ intersectionRatio: 0.2, intersectionRect: rect(400), rootBounds: { height: 800 } }, true, true), true);
  assert.equal(usageFoldSeen({ intersectionRatio: 0, intersectionRect: rect(0), rootBounds: { height: 800 } }, true, true), false);
  assert.equal(usageFoldSeen({ intersectionRatio: 0.2, intersectionRect: rect(399), rootBounds: null }, true, true), false);
  const half = { intersectionRatio: 1, intersectionRect: rect(100), rootBounds: { height: 800 } };
  assert.equal(usageFoldSeen(half, true, true), true);
  assert.equal(usageFoldSeen(half, false, true), false, "a closed fold is not seen");
  assert.equal(usageFoldSeen(half, true, false), false, "nor is one in a hidden tab");
});

test("the windows offered are those within the days kept", () => {
  assert.deepEqual(usageWindows(30), [1, 7, 30]);
  assert.deepEqual(usageWindows(7), [1, 7]);
  assert.deepEqual(usageWindows(3), [1]);
});
