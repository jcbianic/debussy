import { test, afterEach } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { mountComposable, settle, startEach } from "../../test/composable.ts";
import { useReading } from "./useReading.ts";

startEach(import.meta.url);

// The browser's observer, reduced to what the composable asks of it: what it watches and the entries it is told of.
type Entry = { target: Element; isIntersecting: boolean; boundingClientRect: { top: number } };
const observers: FakeObserver[] = [];
class FakeObserver {
  observed: Element[] = [];
  options?: IntersectionObserverInit;
  notify: (entries: Entry[]) => void;
  disconnected = false;
  constructor(notify: (entries: Entry[]) => void, options?: IntersectionObserverInit) { this.notify = notify; this.options = options; observers.push(this); }
  observe(el: Element) { this.observed.push(el); }
  disconnect() { this.disconnected = true; }
}
const el = (id: string) => { const e = document.createElement("h4"); e.id = id; document.body.append(e); return e; };
const with_ = () => { (globalThis as Record<string, unknown>).IntersectionObserver = FakeObserver; };
afterEach(() => { observers.length = 0; delete (globalThis as Record<string, unknown>).IntersectionObserver; document.body.innerHTML = ""; });
const at = (target: Element, isIntersecting: boolean, top: number): Entry => ({ target, isIntersecting, boundingClientRect: { top } });

test("without an observer nothing moves", async () => {
  const { result, unmount } = await mountComposable(() => useReading(() => [el("a"), el("b")]));
  assert.deepEqual(result.value, { at: 0, past: false, end: false });
  await unmount();
});

test("the target read is the last whose head reached the line, and it is past once its head has left the line", async () => {
  with_();
  const [a, b, c] = [el("a"), el("b"), el("c")];
  const { result, unmount } = await mountComposable(() => useReading(() => [a, b, c], { line: () => 80 }));
  const [heads] = observers;
  assert.deepEqual(heads!.observed, [a, b, c]);
  assert.match(heads!.options!.rootMargin!, /^-81px /, "a band on the line");
  assert.deepEqual(result.value, { at: 0, past: false, end: false });
  heads!.notify([at(b, true, 80)]);
  assert.deepEqual(result.value, { at: 1, past: false, end: false }, "its head is on the line");
  heads!.notify([at(b, false, 40)]);
  assert.deepEqual(result.value, { at: 1, past: true, end: false }, "its head went above");
  heads!.notify([at(b, false, 400)]);
  assert.deepEqual(result.value, { at: 0, past: false, end: false }, "back below the line: the first, none reached");
  await unmount();
});

test("the end of the document on screen makes the last target the one read", async () => {
  with_();
  const [a, b] = [el("a"), el("b")];
  const last = el("last");
  const { result, unmount } = await mountComposable(() => useReading(() => [a, b], { end: () => last }));
  const [, ending] = observers;
  assert.deepEqual(ending!.observed, [last]);
  ending!.notify([at(last, true, 700)]);
  assert.deepEqual(result.value, { at: 1, past: false, end: true });
  ending!.notify([at(last, false, 1700)]);
  assert.equal(result.value.end, false);
  await unmount();
});

test("new targets are watched again and the old observers let go", async () => {
  with_();
  const list = ref<Element[]>([el("a")]);
  const { unmount } = await mountComposable(() => useReading(() => list.value));
  list.value = [el("x"), el("y")];
  await settle();
  assert.equal(observers[0]!.disconnected, true);
  assert.deepEqual(observers.at(-1)!.observed.map((e) => e.id), ["x", "y"]);
  await unmount();
  assert.equal(observers.at(-1)!.disconnected, true);
});

test("549:C11 the same targets watched again keep the target read until the observer reports", async () => {
  with_();
  const a = el("a"), b = el("b");
  const list = ref<Element[]>([a, b]);
  const { result, unmount } = await mountComposable(() => useReading(() => list.value));
  observers.at(-1)!.notify([at(b, true, 0)]);
  assert.equal(result.value.at, 1);
  list.value = [a, b];
  await settle();
  assert.equal(result.value.at, 1, "no flash back to the first target");
  await unmount();
});
