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
const install = () => { (globalThis as Record<string, unknown>).IntersectionObserver = FakeObserver; };
afterEach(() => { observers.length = 0; delete (globalThis as Record<string, unknown>).IntersectionObserver; });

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
