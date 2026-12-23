import { test } from "node:test";
import assert from "node:assert/strict";
import { browserReads, readRule, useRead } from "./useRead.ts";
import { gateway, nuxt, mountComposable, startEach } from "../../test/composable.ts";

startEach(import.meta.url);

// A request's payload, as Nuxt holds it: the answers read so far, by key, and the reads that failed; and its reads (`reads`), each with
// the count of its readers, which counts the times it is read again (`executed`).
type App = Parameters<ReturnType<typeof readRule>["getCachedData"]>[1];
const app = (o: { hydrating?: boolean; data?: Record<string, unknown>; errors?: Record<string, unknown>; fixed?: Record<string, unknown>; reads?: Record<string, number> } = {}) => {
  const executed: string[] = [];
  const reads = Object.entries(o.reads ?? {}).map(([k, deps]) => [k, { _deps: deps, execute: async () => { executed.push(k); } }]);
  return Object.assign({ isHydrating: o.hydrating ?? false, payload: { data: o.data ?? {}, _errors: o.errors ?? {} }, static: { data: o.fixed ?? {} }, _asyncData: Object.fromEntries(reads) } as unknown as App, { executed });
};
const behind = () => new Promise<void>((r) => queueMicrotask(r));   // the read behind is asked once Nuxt holds the key's read
const server = readRule(true);
const browser = readRule(false);

test("on the server, a key the layout already read answers what it answered: the page that asks it again draws the same as the header", () => {
  const request = app({ data: { "instance-upkeep": { sessions: ["running"] } } });
  assert.deepEqual(server.getCachedData("instance-upkeep", request, { cause: "initial" }), { sessions: ["running"] });
  assert.equal(server.getCachedData("instance", request, { cause: "initial" }), undefined, "a key not read yet is read");
});

test("on the server, a key asked again while its read is under way joins that read: one read per key per request", () => {
  assert.equal(server.dedupe, "defer");
  assert.equal(browser.dedupe, "cancel", "in the browser the newest ask wins: a watch or the refresh after an act supersedes a read under way");
});

test("on the server, a refresh asked for reads", () => {
  const request = app({ data: { a: 1 } });
  assert.equal(server.getCachedData("a", request, { cause: "refresh:manual" }), undefined);
});

test("in the browser, the payload while it hydrates; then a new reader that reads at once draws the key's last answer, and the key is read again behind it", async () => {
  assert.equal(browser.getCachedData("a", app({ hydrating: true, data: { a: 1 } }), { cause: "initial" }), 1);
  const tab = app({ data: { a: 1 }, reads: { a: 1 } });
  assert.equal(browser.getCachedData("a", tab, { cause: "initial" }), 1, "a page seen again draws at once");
  await behind();
  assert.deepEqual(tab.executed, ["a"], "and reads the key again: its answer wins");
  assert.equal(browser.getCachedData("b", tab, { cause: "initial" }), undefined, "a key never read is read");
  assert.equal(browser.getCachedData("a", app({ data: { a: 1 }, fixed: { a: 2 } }), { cause: "watch" }), 2);
  assert.equal(browser.getCachedData("a", app({ data: { a: 1 }, fixed: { a: 2 } }), { cause: "refresh:manual" }), undefined, "a refresh reads");
});

test("in the browser, no last answer to a reader that does not read at once or draws only what it read, nor of a key whose last read failed", async () => {
  const tab = app({ data: { a: 1, b: 2 }, errors: { b: new Error("502") }, reads: { a: 1, b: 1 } });
  assert.equal(browser.cached({ immediate: false }), browser.getCachedDataFresh, "a holder not shown reads nothing, and draws nothing old");
  assert.equal(browser.cached({ fresh: true }), browser.getCachedDataFresh, "a page that fixes something on the first answer draws it from a read (ADR 0102's seen)");
  assert.equal(browser.cached({}), browser.getCachedData);
  assert.equal(browser.getCachedDataFresh("a", tab, { cause: "initial" }), undefined);
  assert.equal(browser.getCachedData("b", tab, { cause: "initial" }), undefined, "the failure is read again, never the answer before it");
  await behind();
  assert.deepEqual(tab.executed, []);
});

test("in the browser, the key read again behind is read only while a reader holds it", async () => {
  const tab = app({ data: { a: 1 }, reads: { a: 0 } });
  assert.equal(browser.getCachedData("a", tab, { cause: "initial" }), 1);
  await behind();
  assert.deepEqual(tab.executed, []);
});

test("in the browser, a key no reader holds any longer loses its read; its answer is kept among the last keys left, the oldest forgotten", () => {
  const tab = app({ data: { a: 1, b: 2, c: 3, d: 4 }, errors: { a: undefined }, reads: { a: 0, b: 0, c: 1, d: 0 } });
  const rule = readRule(false, 2);
  rule.left(tab, "a");
  assert.deepEqual([Object.keys(tab._asyncData), tab.payload.data], [["b", "c", "d"], { a: 1, b: 2, c: 3, d: 4 }], "the page left lets its reads go");
  rule.left(tab, "c");
  assert.deepEqual(Object.keys(tab._asyncData), ["b", "c", "d"], "a key another reader holds keeps its read");
  rule.left(tab, "b");
  rule.left(tab, "a");   // left again: the newest
  rule.left(tab, "d");
  assert.deepEqual([Object.keys(tab._asyncData), tab.payload.data, tab.payload._errors], [["c"], { a: 1, c: 3, d: 4 }, { a: undefined }], "b, the oldest left, is forgotten");
});

test("in the browser, a key read again since it was left keeps its answer when it would be forgotten", () => {
  const tab = app({ data: { a: 1, b: 2 }, reads: { a: 0, b: 0 } });
  const rule = readRule(false, 1);
  rule.left(tab, "a");
  tab._asyncData.a = { _deps: 1 } as unknown as App["_asyncData"][string];   // a new reader of « a »
  rule.left(tab, "b");
  assert.deepEqual(tab.payload.data, { a: 1, b: 2 });
});

test("in the browser, a key left before the tab's last act is read before it is drawn: the card just archived does not show on its board", () => {
  let acts = 0;
  const tab = app({ data: { a: 1, b: 2 }, reads: { a: 0, b: 0 } });
  const rule = readRule(false, 8, () => acts);
  rule.left(tab, "a");
  acts += 1;   // the tab archived a card
  rule.left(tab, "b");
  assert.equal(rule.getCachedData("a", tab, { cause: "initial" }), undefined, "left before the act: read");
  assert.equal(rule.getCachedData("b", tab, { cause: "initial" }), 2, "left after it: drawn at once, read behind");
});

test("in the browser, a reader's first ask joins the read under way, unless that read began before the tab's last act", async () => {
  let acts = 0;
  const rule = readRule(false, 8, () => acts);
  assert.equal(rule.first("a"), "defer", "nothing is under way: it reads");
  let answer!: (n: number) => void;
  const under = rule.noted("a", () => new Promise<number>((r) => { answer = r; }));
  assert.equal(rule.first("a"), "defer", "the shell and the page ask the boards at once: one read");
  acts += 1;
  assert.equal(rule.first("a"), "cancel", "a read begun before the act may say the state before it");
  assert.equal(rule.first("b"), "defer");
  const newer = rule.noted("a", async () => 2);
  assert.equal(rule.first("a"), "defer", "the newest read began after the act");
  answer(1);
  assert.deepEqual([await under, await newer], [1, 2]);
  await assert.rejects(rule.noted("a", async () => { throw new Error("502"); }), /502/);
  acts += 1;
  assert.equal(rule.first("a"), "defer", "a read that ended, a failure included, is under way no longer");
});

const read = (key: string) => useRead(key, async () => 1);

test("596:R1 a read begun inside browserReads is not the server's", async () => {
  gateway.on("GET /x", 1);
  const { unmount } = await mountComposable(() => {
    read("outside");
    browserReads(() => read("inside"));
    browserReads(() => read("home"), true);
    browserReads(() => read("off"), false);
  });
  assert.notEqual(nuxt.options.get("outside")?.server, false, "a read outside is the server's");
  assert.equal(nuxt.options.get("inside")?.server, false);
  assert.notEqual(nuxt.options.get("home")?.server, false, "the page that draws it reads it at the server");
  assert.equal(nuxt.options.get("off")?.server, false);
  await unmount();
});

test("596:R2 browserReads gives the flag back, after a throw and when nested", async () => {
  const { unmount } = await mountComposable(() => {
    browserReads(() => { read("a"); browserReads(() => read("b")); read("c"); });
    assert.throws(() => browserReads(() => { throw new Error("no"); }), /no/);
    read("d");
    assert.equal(browserReads(() => 7), 7, "what make returns is returned");
  });
  assert.deepEqual(["a", "b", "c", "d"].map((k) => nuxt.options.get(k)?.server === false), [true, true, true, false]);
  await unmount();
});
