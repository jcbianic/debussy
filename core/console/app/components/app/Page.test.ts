import { test, afterEach } from "node:test";
import assert from "node:assert/strict";
import { h } from "vue";
import { mount } from "../../../test/mount.ts";
import Page from "./Page.vue";

// The browser's observer, reduced to what the page asks of it: the entries it is told of, and whether it was disconnected.
type Entry = { isIntersecting: boolean; boundingClientRect: { bottom: number } };
const observers: FakeObserver[] = [];
class FakeObserver {
  disconnected = false;
  observed: unknown[] = [];
  notify: (entries: Entry[]) => void;
  options?: IntersectionObserverInit;
  constructor(notify: (entries: Entry[]) => void, options?: IntersectionObserverInit) { this.notify = notify; this.options = options; observers.push(this); }
  observe(el: unknown) { this.observed.push(el); }
  disconnect() { this.disconnected = true; }
}
const seen = (isIntersecting: boolean, bottom: number) => observers.at(-1)!.notify([{ isIntersecting, boundingClientRect: { bottom } }]);
const slots = { title: () => h("span", "Un titre") };
// The document as the page reads it: its height, the window's, the scroll, and the header's own height. All of it is the test's own for
// as long as it runs (`pnpm test` shares one process between files): what it redefines is put back as it was after each test.
const HEAD = 90;
type Held = { target: object; key: string; was: PropertyDescriptor | undefined };
const held: Held[] = [];
const define = (target: object, key: string, descriptor: PropertyDescriptor) => {
  if (!held.some((h) => h.target === target && h.key === key)) held.push({ target, key, was: Object.getOwnPropertyDescriptor(target, key) });
  Object.defineProperty(target, key, { configurable: true, ...descriptor });
};
const document_ = (scrollHeight: number, scrollY = 30) => {
  define(document.documentElement, "scrollHeight", { value: scrollHeight });
  define(window, "innerHeight", { value: 800 });
  define(window, "scrollY", { value: scrollY });
};
const install = () => {
  (globalThis as Record<string, unknown>).IntersectionObserver = FakeObserver;
  define(HTMLElement.prototype, "offsetHeight", { get() { return (this as HTMLElement).classList.contains("page-head") ? HEAD : 0; } });
  document_(2000);
};
afterEach(() => {
  observers.length = 0;
  delete (globalThis as Record<string, unknown>).IntersectionObserver;
  for (const { target, key, was } of held.splice(0).reverse()) {
    if (was) Object.defineProperty(target, key, was);
    else Reflect.deleteProperty(target, key);
  }
});

test("the header turns compact when what sits above it leaves by the top, and unfolds when it comes back", async () => {
  install();
  const { find, set } = await mount(Page, {}, slots);
  const page = () => find(".page")!;
  assert.equal(page().hasAttribute("data-compact"), false);
  assert.equal(observers.length, 1);
  seen(false, 10);
  await set({});
  assert.equal(page().hasAttribute("data-compact"), true);
  seen(true, 80);
  await set({});
  assert.equal(page().hasAttribute("data-compact"), false);
});

test("a page that overflows the window by less than the header's height stays expanded, or the shorter document would bring the sentinel back and flip it for ever", async () => {
  install();
  document_(800 + HEAD - 22);  // the sentinel leaves at a scroll of -22 (it sits at 0, the scroll is 30, the bar 52): a document 90 px shorter keeps no more than that, and not past it
  const { find, set } = await mount(Page, {}, slots);
  seen(false, 10);
  await set({});
  assert.equal(find(".page")!.hasAttribute("data-compact"), false);
  document_(800 + HEAD - 21);  // one px more of scroll: the sentinel stays out of view once the header is compact
  seen(false, 10);
  await set({});
  assert.equal(find(".page")!.hasAttribute("data-compact"), true);
  document_(800 + 10);  // compact already: the header stays so while it is out of view, whatever the room
  seen(false, 5);
  await set({});
  assert.equal(find(".page")!.hasAttribute("data-compact"), true);
});

test("the observer is disconnected with the page", async () => {
  install();
  const { unmount } = await mount(Page, {}, slots);
  assert.equal(observers[0]!.disconnected, false);
  unmount();
  assert.equal(observers[0]!.disconnected, true);
});

test("what leaves by the bottom of the window does not make the header compact", async () => {
  install();
  const { find, set } = await mount(Page, {}, slots);
  seen(false, 900);
  await set({});
  assert.equal(find(".page")!.hasAttribute("data-compact"), false);
});

test("the observer reads from under the shell's bar and watches the sentinel", async () => {
  install();
  const { find } = await mount(Page, {}, slots);
  assert.equal(observers[0]!.options?.rootMargin, "-52px 0px 0px 0px");
  assert.deepEqual(observers[0]!.observed, [find(".page__sentinel")]);
});

test("without an observer in the window, the page draws all the same", async () => {
  const { find } = await mount(Page, {}, slots);
  assert.ok(find(".page-head"));
  assert.equal(find(".page")!.hasAttribute("data-compact"), false);
});

test("a page with no title has no header to keep, so no sentinel nor observer", async () => {
  install();
  const { find } = await mount(Page, {}, { default: () => h("p", "Le contenu") });
  assert.equal(find(".page__sentinel"), null);
  assert.equal(observers.length, 0);
});
