import { test } from "node:test";
import assert from "node:assert/strict";
import { whenNear } from "./near.ts";

test("without an observer, everything is near at once", () => {
  const before = globalThis.IntersectionObserver;
  Reflect.deleteProperty(globalThis, "IntersectionObserver");
  let near = 0;
  try { whenNear(document.createElement("i"), () => { near += 1; }); } finally { globalThis.IntersectionObserver = before; }
  assert.equal(near, 1);
});

test("one observer for all: each told once, and it is let go when nothing waits", (t) => {
  const before = globalThis.IntersectionObserver;
  t.after(() => { globalThis.IntersectionObserver = before; });
  let made = 0, gone = 0, say: (seen: { isIntersecting: boolean; target: Element }[]) => void = () => {};
  Object.assign(globalThis, { IntersectionObserver: class { constructor(f: typeof say) { made += 1; say = f; } observe() { /* the test says */ } unobserve() { /* told */ } disconnect() { gone += 1; } } });
  const [a, b] = [document.createElement("i"), document.createElement("i")];
  const near: string[] = [];
  whenNear(a, () => near.push("a"));
  const stop = whenNear(b, () => near.push("b"));
  say([{ isIntersecting: true, target: a }, { isIntersecting: false, target: b }]);
  assert.deepEqual([near, made, gone], [["a"], 1, 0]);
  stop();
  assert.deepEqual([near, made, gone], [["a"], 1, 1]);
});
