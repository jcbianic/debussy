import { test } from "node:test";
import assert from "node:assert/strict";
import { readRule } from "./useRead.ts";

// A request's payload, as Nuxt holds it: the answers read so far, by key; and its reads (`reads`), each with the count of its readers.
type App = Parameters<ReturnType<typeof readRule>["getCachedData"]>[1];
const app = (o: { hydrating?: boolean; data?: Record<string, unknown>; fixed?: Record<string, unknown>; reads?: Record<string, number> } = {}) =>
  ({
    isHydrating: o.hydrating ?? false, payload: { data: o.data ?? {}, _errors: {} }, static: { data: o.fixed ?? {} },
    _asyncData: Object.fromEntries(Object.entries(o.reads ?? {}).map(([k, deps]) => [k, { _deps: deps }])),
  }) as unknown as App;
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

test("in the browser, Nuxt's own rule: the payload while it hydrates, then a read", () => {
  assert.equal(browser.getCachedData("a", app({ hydrating: true, data: { a: 1 } }), { cause: "initial" }), 1);
  assert.equal(browser.getCachedData("a", app({ data: { a: 1 } }), { cause: "initial" }), undefined, "after hydration, a new reader reads");
  assert.equal(browser.getCachedData("a", app({ data: { a: 1 }, fixed: { a: 2 } }), { cause: "watch" }), 2);
  assert.equal(browser.getCachedData("a", app({ data: { a: 1 }, fixed: { a: 2 } }), { cause: "refresh:manual" }), undefined);
});

test("in the browser, a key no reader holds any longer loses its read and its answer: the tab keeps no page it left", () => {
  const tab = app({ data: { a: 1, b: 2 }, reads: { a: 0, b: 1 } });
  tab.payload._errors.a = undefined;
  browser.left(tab, "a");
  assert.deepEqual([Object.keys(tab._asyncData), Object.keys(tab.payload.data), Object.keys(tab.payload._errors)], [["b"], ["b"], []]);
  browser.left(tab, "b");
  assert.deepEqual([Object.keys(tab._asyncData), tab.payload.data], [["b"], { b: 2 }], "a key another reader holds keeps both");
});
