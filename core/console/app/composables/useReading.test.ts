import { test, afterEach } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { mountComposable, settle, startEach } from "../../test/composable.ts";
import { useReading } from "./useReading.ts";

startEach(import.meta.url);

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
const tops = new Map<Element, number>();   // where each head is now (happy-dom lays nothing out): below the window until a test moves it
const el = (id: string) => {
  const e = document.createElement("h4");
  e.id = id;
  e.getBoundingClientRect = () => ({ top: tops.get(e) ?? 10_000 }) as DOMRect;
  document.body.append(e);
  return e;
};
const with_ = () => { (globalThis as Record<string, unknown>).IntersectionObserver = FakeObserver; };
afterEach(() => { observers.length = 0; tops.clear(); delete (globalThis as Record<string, unknown>).IntersectionObserver; document.body.innerHTML = ""; });
/** The entry the band gives for a head now at `top`, which is where it is from then on. */
const at = (target: Element, isIntersecting: boolean, top: number): Entry => { tops.set(target, top); return { target, isIntersecting, boundingClientRect: { top } }; };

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

test("targets drawn anew, the same ids in new elements, are watched again; a change that leaves them as they were is not", async () => {
  with_();
  el("a");
  el("b");
  const { unmount } = await mountComposable(() => useReading(() => ["a", "b"].flatMap((id) => document.getElementById(id) ?? [])));
  assert.equal(observers.length, 1);
  document.body.append(document.createElement("p"));   // something else drawn
  await settle();
  assert.equal(observers.length, 1);
  document.body.innerHTML = "";   // the text drawn again in another form: its headings are new elements
  const [a, b] = [el("a"), el("b")];
  await settle();
  assert.equal(observers[0]!.disconnected, true);
  assert.deepEqual(observers.at(-1)!.observed, [a, b]);
  await unmount();
  assert.equal(observers.at(-1)!.disconnected, true);
});

test("a jump that carries a head past the band without touching it is told by the next entry: every head is placed from where it is", async () => {
  with_();
  const [a, b, c] = [el("a"), el("b"), el("c")];
  const { result, unmount } = await mountComposable(() => useReading(() => [a, b, c], { line: () => 80 }));
  const [heads] = observers;
  tops.set(b, -900);   // read past: b above the line
  heads!.notify([at(c, true, 80)]);
  assert.deepEqual(result.value, { at: 2, past: false, end: false });
  tops.set(b, 1900);   // a link to a: a on the line, b far below, c further; only a's entry comes
  tops.set(c, 2800);
  heads!.notify([at(a, true, 80), { target: c, isIntersecting: false, boundingClientRect: { top: 2800 } }]);
  assert.deepEqual(result.value, { at: 0, past: false, end: false }, "b, carried below without touching the band, is no longer reached");
  await unmount();
});
