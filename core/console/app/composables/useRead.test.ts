import { test } from "node:test";
import assert from "node:assert/strict";
import { sameInRequest } from "./useRead.ts";

// A request's payload, as Nuxt holds it: the answers read so far, by key.
const app = (o: { hydrating?: boolean; data?: Record<string, unknown>; fixed?: Record<string, unknown> } = {}) =>
  ({ isHydrating: o.hydrating ?? false, payload: { data: o.data ?? {} }, static: { data: o.fixed ?? {} } }) as unknown as Parameters<typeof sameInRequest>[1];

test("on the server, a key the layout already read answers what it answered: the page that asks it again draws the same as the header", () => {
  const request = app({ data: { "instance-upkeep": { sessions: ["running"] } } });
  assert.deepEqual(sameInRequest("instance-upkeep", request, { cause: "initial" }, true), { sessions: ["running"] });
  assert.equal(sameInRequest("instance", request, { cause: "initial" }, true), undefined, "a key not read yet is read");
});

test("on the server, a refresh asked for reads", () => {
  const request = app({ data: { a: 1 } });
  assert.equal(sameInRequest("a", request, { cause: "refresh:manual" }, true), undefined);
});

test("in the browser, Nuxt's own rule: the payload while it hydrates, then a read", () => {
  assert.equal(sameInRequest("a", app({ hydrating: true, data: { a: 1 } }), { cause: "initial" }, false), 1);
  assert.equal(sameInRequest("a", app({ data: { a: 1 } }), { cause: "initial" }, false), undefined, "after hydration, a new reader reads");
  assert.equal(sameInRequest("a", app({ data: { a: 1 }, fixed: { a: 2 } }), { cause: "watch" }, false), 2);
  assert.equal(sameInRequest("a", app({ data: { a: 1 }, fixed: { a: 2 } }), { cause: "refresh:manual" }, false), undefined);
});
