import { test, afterEach } from "node:test";
import assert from "node:assert/strict";
import { nextTick } from "vue";
import { mount } from "../../../../../test/mount.ts";
import { nuxt, reset } from "../../../../../test/nuxt.ts";
import Outline from "./Outline.vue";

// The browser's observer, reduced to what the outline asks of it: what it watches and the entries it is told of.
type Entry = { target: { id: string }; isIntersecting: boolean; boundingClientRect: { top: number } };
const observers: FakeObserver[] = [];
class FakeObserver {
  observed: { id: string }[] = [];
  notify: (entries: Entry[]) => void;
  constructor(notify: (entries: Entry[]) => void) { this.notify = notify; observers.push(this); }
  observe(el: { id: string }) { this.observed.push(el); }
  disconnect() { /* nothing is kept */ }
}
const ENTRIES = [
  { id: "md-a", text: "Problème", from: 3, under: [{ id: "md-a1", text: "Détail", from: 6, under: [] }] },
  { id: "md-b", text: "Solution", from: 9, under: [] },
  { id: "md-c", text: "Périmètre", from: 12, under: [] },
];
const tops = new Map<string, number>();   // where each heading is (happy-dom lays nothing out): below the window until a test says
const document_ = () => {
  document.body.innerHTML = `<div class="card-artifact"><div class="md"><h4 id="md-a"></h4><h4 id="md-a1"></h4><h4 id="md-b"></h4><h4 id="md-c"></h4><p id="last"></p></div></div>`;
  for (const h of document.querySelectorAll("h4")) h.getBoundingClientRect = () => ({ top: tops.get(h.id) ?? 10_000 }) as DOMRect;
};
/** The band's entry for a heading now at `top`, which is where it is from then on. */
const seen = (id: string, isIntersecting: boolean, top: number): Entry => { tops.set(id, top); return { target: { id }, isIntersecting, boundingClientRect: { top } }; };
const marked = (find: (s: string) => Element | null, all: (s: string) => Element[]) => all("a").filter((a) => a.getAttribute("aria-current") === "location").map((a) => a.textContent);
afterEach(() => { observers.length = 0; tops.clear(); delete (globalThis as Record<string, unknown>).IntersectionObserver; document.body.innerHTML = ""; reset(); });

test("it draws the sections as nested lists of links that keep the query and replace the address", async () => {
  nuxt.route.query = { f: "2" };
  const { find, findAll } = await mount(Outline, { entries: ENTRIES });
  assert.equal(find("nav")?.getAttribute("aria-label"), "Sommaire");
  assert.deepEqual(findAll("nav > ul > li").map((li) => li.firstElementChild?.textContent), ["Problème", "Solution", "Périmètre"]);
  const detail = find("nav ul ul a");
  assert.deepEqual([detail?.textContent, detail?.getAttribute("href"), detail?.getAttribute("title"), detail?.hasAttribute("data-replace")], ["Détail", "?f=2#md-a1", "Détail", true]);
});

test("the section being read is the last whose heading reached the line, and the last when the end of the document is on screen", async () => {
  (globalThis as Record<string, unknown>).IntersectionObserver = FakeObserver;
  document_();
  const { find, findAll } = await mount(Outline, { entries: ENTRIES });
  assert.deepEqual(marked(find, findAll), ["Problème"]);
  const [headings, end] = observers;
  assert.deepEqual(headings!.observed.map((el) => el.id), ["md-a", "md-a1", "md-b", "md-c"]);
  assert.deepEqual(end!.observed.map((el) => el.id), ["last"]);
  headings!.notify([seen("md-b", true, 0)]);
  await nextTick();
  assert.deepEqual(marked(find, findAll), ["Solution"]);
  headings!.notify([seen("md-b", false, 400)]);
  await nextTick();
  assert.deepEqual(marked(find, findAll), ["Problème"]);
  end!.notify([{ target: { id: "last" }, isIntersecting: true, boundingClientRect: { top: 700 } }]);
  await nextTick();
  assert.deepEqual(marked(find, findAll), ["Périmètre"]);
});

test("without an observer it draws, and marks nothing", async () => {
  const { findAll, find } = await mount(Outline, { entries: ENTRIES });
  assert.equal(findAll("a").length, 4);
  assert.deepEqual(marked(find, findAll), []);
});

test("415:C10 an entry counts the items waiting in its section, and says so to a screen reader", async () => {
  const { findAll } = await mount(Outline, { entries: ENTRIES, counts: { "md-a": 3, "md-a1": 1 } });
  assert.deepEqual(findAll("li").map((li) => li.querySelector(":scope > .card-outline__pending")?.textContent ?? null), ["3", "1", null, null]);
  assert.equal(findAll("a")[0]!.getAttribute("aria-label"), "Problème, 3 en attente");
  assert.equal(findAll("a")[2]!.getAttribute("aria-label"), null);
});

test("a heading a link brought to the top of the frame the text scrolls in, under its border, is the section read", async () => {
  (globalThis as Record<string, unknown>).IntersectionObserver = FakeObserver;
  document_();
  const frame = document.querySelector<HTMLElement>(".card-artifact")!;
  frame.style.overflowY = "auto";
  frame.getBoundingClientRect = () => ({ top: 120, bottom: 700 }) as DOMRect;
  Object.defineProperty(frame, "clientTop", { value: 1 });
  const { find, findAll } = await mount(Outline, { entries: ENTRIES });
  observers[0]!.notify([seen("md-a", false, -200), seen("md-a1", false, -100), seen("md-b", false, 121)]);
  await nextTick();
  assert.deepEqual(marked(find, findAll), ["Solution"]);
});

test("when the document scrolls, the line is the page's own", async () => {
  (globalThis as Record<string, unknown>).IntersectionObserver = FakeObserver;
  document.documentElement.style.scrollPaddingTop = "80px";
  document_();
  const { find, findAll } = await mount(Outline, { entries: ENTRIES });
  observers[0]!.notify([seen("md-a", false, -200), seen("md-a1", false, 80), seen("md-b", false, 82)]);
  await nextTick();
  assert.deepEqual(marked(find, findAll), ["Détail"]);
  document.documentElement.style.scrollPaddingTop = "";
});
