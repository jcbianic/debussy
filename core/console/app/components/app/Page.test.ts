import { test, afterEach } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { h, ref } from "vue";
import { mount } from "../../../test/mount.ts";
import { nuxt } from "../../../test/nuxt.ts";
import { settle } from "../../../test/composable.ts";
import Page from "./Page.vue";
import { asideFocus, asideToggle, useAside } from "../../composables/useShell.ts";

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
  if (resizeWas) Object.defineProperty(globalThis, "ResizeObserver", resizeWas); else if (globalThis.ResizeObserver === (FakeResize as unknown)) Reflect.deleteProperty(globalThis, "ResizeObserver");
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

test("with head=line the page is compact and its header a line from the mount, with no observer; without it nothing changes", async () => {
  install();
  const line = await mount(Page, { head: "line" }, slots);
  assert.equal(line.find(".page")!.hasAttribute("data-compact"), true);
  assert.equal(line.find(".page")!.getAttribute("data-head"), "line");
  assert.equal(observers.length, 0);
  assert.equal(line.find(".page__sentinel"), null);
  line.unmount();
  const plain = await mount(Page, {}, slots);
  assert.equal(plain.find(".page")!.hasAttribute("data-compact"), false);
  assert.equal(plain.find(".page")!.hasAttribute("data-head"), false);
  assert.equal(observers.length, 1);
});

test("with head=card the header stays a card: never compact, no sentinel nor observer, and it does not stick (the CSS says it scrolls away)", async () => {
  install();
  const card = await mount(Page, { head: "card" }, slots);
  assert.equal(card.find(".page")!.hasAttribute("data-compact"), false);
  assert.equal(card.find(".page")!.getAttribute("data-head"), "card");
  assert.equal(observers.length, 0);
  assert.equal(card.find(".page__sentinel"), null);
  const css = readFileSync(new URL("../../assets/css/components/page.css", import.meta.url), "utf8");
  assert.match(css, /\.page\[data-head="card"\] \.page-head \{[^}]*position: static/);
});

// What CSS decides, read from the sheets: a component test cannot lay a page out, but it can hold that the compact header docks to the bar by variables alone.
const sheet = (name: string) => readFileSync(new URL(`../../assets/css/components/${name}`, import.meta.url), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
const rule = (css: string, selector: string) => css.match(new RegExp(`^${selector.replace(/[.[\]()$^*+?|]/g, "\\$&")}\\s*\\{([^}]*)\\}`, "m"))?.[1] ?? "";

test("the compact header docks to the bar, square and full width, and what sticks under it reads one variable", () => {
  const page = sheet("page.css");
  const head = rule(page, ".page[data-compact] .page-head");
  assert.match(head, /top:\s*var\(--sk-bar-h\)/, "docked to the bar, not to the dock under it");
  assert.match(head, /border-radius:\s*0/);
  assert.match(head, /box-shadow:\s*none/);
  assert.match(head, /min-height:\s*var\(--sk-head-h\)/);
  assert.match(head, /margin:\s*0 calc\(-1 \* var\(--sk-bleed-r\)\) 12px calc\(-1 \* var\(--sk-bleed-l\)\)/, "it bleeds over the page's side padding");
  assert.match(rule(page, ".page-dock"), /top:\s*var\(--sk-dock-compact\)/);
  assert.match(rule(sheet("topbar.css"), ":root"), /--sk-dock-compact:\s*calc\(var\(--sk-bar-h\) \+ var\(--sk-head-h\)\)/);
  for (const name of ["page.css", "card.css", "card-captures.css", "card-timeline.css", "card-artifact.css", "card-relations.css", "card-page.css"]) assert.doesNotMatch(sheet(name), /--sk-dock\) \+ 56px|--sk-card-stick/, `${name} repeats the dock and the header's height`);
});

test("a page with a rail does not bleed on the rail's side", () => {
  assert.match(rule(sheet("page.css"), ".page[data-rail]"), /--sk-bleed-r:\s*0px/);
});

test("the page tells what is docked beside its content where the header's foot is: its docking height plus its own, as it is now", async () => {
  install();
  const realComputed = window.getComputedStyle;
  define(globalThis, "getComputedStyle", { value: () => ({ top: "68px" }) });
  define(window, "getComputedStyle", { value: () => ({ top: "68px" }) });
  try {
    const { find } = await mount(Page, {}, slots);
    assert.equal((find(".page") as HTMLElement).style.getPropertyValue("--sk-head-bottom"), `${68 + HEAD}px`);
  } finally {
    define(window, "getComputedStyle", { value: realComputed });
  }
});

test("the line header keeps its meta in view, its actions unscrolled, touches the bar and is the container its children degrade by", () => {
  const page = sheet("page.css");
  assert.match(rule(page, ".page[data-head=\"line\"] .page-head"), /container-type:\s*inline-size/);
  assert.match(rule(page, ".page[data-head=\"line\"], .page[data-head=\"line\"][data-rail]"), /padding-top:\s*0/, "a page with a rail too");
  assert.match(rule(page, ".page[data-head=\"line\"] .page-head__actions"), /overflow-x:\s*visible/);
  assert.doesNotMatch(rule(page, ".page[data-head=\"line\"] .page-head__actions"), /overflow-x:\s*auto/);
  const meta = rule(page, ".page[data-head=\"line\"] .page-head__main > :not(.page-title, :focus-within)");
  assert.match(meta, /position:\s*static/);
  assert.match(meta, /clip-path:\s*none/);
});

test("561:C1 a wide page folds the sidebar for its room, and leaves it folded when it leaves", async () => {
  const folded = () => nuxt.states.get("sidebar-squeezed")?.value ?? false;
  nuxt.states.clear();
  const plain = await mount(Page, {}, slots);
  assert.equal(folded(), false, "a page that does not ask leaves the sidebar as it is");
  plain.unmount();
  const { unmount } = await mount(Page, { wide: true }, slots);
  assert.equal(folded(), true);
  unmount();
  await settle();
  assert.equal(folded(), true);
});

test("the next wide page claims the sidebar before the previous one leaves: the fold stays, and the Director's unfold with it", async () => {
  const state = () => nuxt.states.get("sidebar-squeezed")!;
  const first = await mount(Page, { wide: true }, slots);
  state().value = false;   // the Director unfolds the sidebar
  const second = await mount(Page, { wide: true }, slots);
  first.unmount();
  await settle();
  assert.equal(state().value, false);
  second.unmount();
  await settle();
  assert.equal(state().value, false);
  const third = await mount(Page, { wide: true }, slots);
  assert.equal(state().value, true, "a page shown afresh folds it again");
  third.unmount();
  await settle();
});

test("the folded rail's gutter draws a section's alert count on its icon, said in its label", () => {
  const rail = readFileSync(new URL("./PageRail.vue", import.meta.url), "utf8");
  assert.match(rail, /v-else-if="s\.alert"[^>]*class="page__tally"/);
  assert.match(rail, /:aria-label="railName\(s\)"/, "the count is said, not only drawn");
});

test("a page that arrives from another card carries its move and is inert until it has arrived, then says so once", async () => {
  document.documentElement.style.setProperty("--sk-move", "60ms");   // no CSS in a test: the token is the test's, long enough to be seen
  try {
    const { find, emitted } = await mount(Page, { move: "forward" }, slots);
    assert.equal(find(".page")!.getAttribute("data-move"), "forward");
    assert.equal(find(".page")!.hasAttribute("inert"), true);
    assert.equal(emitted.arrived?.length ?? 0, 0);
    await new Promise((r) => setTimeout(r, 90));
    assert.equal(find(".page")!.hasAttribute("data-move"), false);
    assert.equal(find(".page")!.hasAttribute("inert"), false);
    assert.equal(emitted.arrived?.length, 1);
  } finally { document.documentElement.style.removeProperty("--sk-move"); }
});

test("a page that arrives back carries it", async () => {
  document.documentElement.style.setProperty("--sk-move", "60ms");
  try {
    const { find } = await mount(Page, { move: "back" }, slots);
    assert.equal(find(".page")!.getAttribute("data-move"), "back");
  } finally { document.documentElement.style.removeProperty("--sk-move"); }
});

test("a page with no move has neither the attribute nor inertia, and says nothing of an arrival", async () => {
  const { find, emitted } = await mount(Page, {}, slots);
  await new Promise((r) => setTimeout(r, 10));
  assert.equal(find(".page")!.hasAttribute("data-move"), false);
  assert.equal(find(".page")!.hasAttribute("inert"), false);
  assert.equal(emitted.arrived, undefined);
});

test("the unfolded rail is a column of the page: no box, a rule on its left from the bar down, its head docked under the bar", () => {
  const page = sheet("page.css");
  const rail = rule(page, ".page__rail");
  assert.doesNotMatch(rail, /box-shadow|backdrop-filter|border-radius/);
  assert.match(rail, /border-left:\s*var\(--sk-stroke\) solid var\(--sk-line\)/);
  assert.match(rail, /top:\s*var\(--sk-bar-h\)/);
  assert.match(rail, /max-height:\s*calc\(100dvh - var\(--sk-bar-h\)\)/);
  assert.match(rule(page, ".page[data-rail]"), /gap:\s*0/);
  assert.match(rule(page, ".page[data-rail] .page__main"), /padding-right:\s*24px/);
  assert.doesNotMatch(page, /margin-top:\s*14px/);
  const head = rule(page, ".page__rail-head");
  assert.match(head, /top:\s*0/, "stuck at the top of the rail, which itself is stuck to the bar");
  assert.match(head, /height:\s*var\(--sk-head-h\)/);
  assert.match(head, /background:\s*var\(--sk-docked\)/);
});

test("keep-tools reaches the header: its tools stay where the compact header keeps its first level", async () => {
  install();
  const withTools = { ...slots, tools: () => h("span", "Tools") };
  const kept = await mount(Page, { keepTools: true }, withTools);
  assert.equal(kept.find("header.page-head")!.getAttribute("data-tools"), "kept");
  const plain = await mount(Page, {}, withTools);
  assert.equal(plain.find("header.page-head")!.getAttribute("data-tools"), "");
});

// The room a page's content asks (`needs`): the width of the page, the rail's column taken, against what the page needs; a `needs` that comes and goes (the card's tab of a walkthrough) folds the rail, then gives it back.
class FakeResize { static all: FakeResize[] = []; notify: () => void; constructor(notify: () => void) { this.notify = notify; FakeResize.all.push(this); } observe() { this.notify(); } disconnect() {} }   // the browser's observer reports the size once observed
const resizeWas = Object.getOwnPropertyDescriptor(globalThis, "ResizeObserver");   // the process is shared: what was there is put back
const roomy = (width: number) => {
  Object.defineProperty(globalThis, "ResizeObserver", { value: FakeResize, configurable: true, writable: true });
  FakeResize.all.length = 0;
  define(HTMLElement.prototype, "clientWidth", { get() { return (this as HTMLElement).classList.contains("page") ? width : 0; } });
};
const railSlots = { ...slots, rail: () => h("div", "rail") };
const railFolded = () => nuxt.states.get("aside-squeezed")?.value ?? false;

test("458:C11 a needs that arrives folds the rail for lack of room, and one that leaves gives it back", async () => {
  roomy(1300);
  nuxt.states.clear();
  const { set } = await mount(Page, {}, railSlots);
  assert.equal(railFolded(), false);
  await set({ needs: 1200 });
  assert.equal(railFolded(), true, "1300px less the rail's column leave less than 1200");
  await set({ needs: undefined });
  assert.equal(railFolded(), false, "the rail is given back");
  await set({ needs: 100 });
  assert.equal(railFolded(), false, "room enough");
});

test("458:C11 a needs fixed from the mount keeps its behaviour (the boards)", async () => {
  roomy(1000);
  nuxt.states.clear();
  await mount(Page, { needs: 922 }, railSlots);
  assert.equal(railFolded(), true);
});

test("459 a needs that changes, the fold follows the measure, directly", async () => {
  roomy(1300);
  nuxt.states.clear();
  const { set } = await mount(Page, {}, railSlots);
  await set({ needs: 1200 });
  assert.equal(railFolded(), true);
  await set({ needs: 100 });
  assert.equal(railFolded(), false, "a need that fits gives the rail back, with no need between");
});

test("459 the Director's unfold wins until the need changes, then the fold follows the measure", async () => {
  roomy(1300);
  nuxt.states.clear();
  const { set } = await mount(Page, {}, railSlots);
  await set({ needs: 1200 });
  const aside = useAside();
  asideToggle(aside);
  assert.equal(railFolded(), false);
  await set({ needs: 1250 });
  assert.equal(railFolded(), true);
});

// 459: `focus`, the mode of a page, asked by the page; the rail is a gutter from the first render, the Director's unfold holds while it keeps its value.
test("459:C2 focus from the mount: the rail is a gutter and the root carries data-focus, at the first render", async () => {
  nuxt.states.clear();
  const { find } = await mount(Page, { focus: true }, railSlots);
  assert.equal(railFolded(), true);
  assert.ok(find(".page[data-focus][data-folded]"));
});

test("459 the claim comes before the focus: a page that follows an unfolded one is in focus", async () => {
  nuxt.states.clear();
  await mount(Page, { focus: true }, railSlots);
  asideFocus(useAside());
  assert.equal(railFolded(), false);
  await mount(Page, { focus: true }, railSlots);
  assert.equal(railFolded(), true);
});

test("459:C8 the Director's unfold holds while focus stays true; false gives the rail back; true again folds it", async () => {
  nuxt.states.clear();
  const { set, find } = await mount(Page, { focus: true }, railSlots);
  asideFocus(useAside());
  assert.equal(railFolded(), false);
  await set({ focus: true });
  assert.equal(railFolded(), false);
  await set({ focus: false });
  assert.equal(railFolded(), false);
  assert.equal(find(".page")!.hasAttribute("data-focus"), false);
  await set({ focus: true });
  assert.equal(railFolded(), true);
});

test("459 focus wins over needs", async () => {
  roomy(1000);
  nuxt.states.clear();
  await mount(Page, { focus: false, needs: 5000 }, railSlots);
  assert.equal(railFolded(), false);
});

test("459 focus without a rail is ignored", async () => {
  nuxt.states.clear();
  const { find } = await mount(Page, { focus: true }, slots);
  assert.equal(find(".page")!.hasAttribute("data-focus"), false);
});

test("459 a page that passes no focus never carries data-focus, even folded for room", async () => {
  roomy(1000);
  nuxt.states.clear();
  const { find } = await mount(Page, { needs: 922 }, railSlots);
  assert.equal(railFolded(), true);
  assert.ok(find(".page[data-folded]"));
  assert.equal(find(".page")!.hasAttribute("data-focus"), false);
});

// 539: `railWide`, the page's rail is for reading long: 480 px, the sidebar folded for it while it is a column. The shell knows the widths, the page only says why.
const sidebarFolded_ = () => nuxt.states.get("sidebar-squeezed")?.value ?? false;

test("539:C1 rail-wide marks the root from the first render; without it, never", async () => {
  nuxt.states.clear();
  const wide = await mount(Page, { railWide: true }, railSlots);
  assert.equal(wide.find(".page")!.hasAttribute("data-rail-wide"), true);
  wide.unmount();
  const plain = await mount(Page, {}, railSlots);
  assert.equal(plain.find(".page")!.hasAttribute("data-rail-wide"), false);
  plain.unmount();
  const none = await mount(Page, { railWide: true }, slots);
  assert.equal(none.find(".page")!.hasAttribute("data-rail-wide"), false, "no rail, nothing to widen");
});

test("539:C1 rail-wide folds the sidebar once mounted", async () => {
  nuxt.states.clear();
  const { set, unmount } = await mount(Page, {}, railSlots);
  assert.equal(sidebarFolded_(), false);
  await set({ railWide: true });
  await settle();
  assert.equal(sidebarFolded_(), true);
  unmount();
  await settle();
});

test("561:C4 rail-wide that turns false, or a page that leaves, leaves the sidebar folded", async () => {
  nuxt.states.clear();
  const { set, unmount } = await mount(Page, { railWide: true }, railSlots);
  await settle();
  await set({ railWide: false });
  await settle();
  assert.equal(sidebarFolded_(), true, "the conversation closed: the sidebar stays folded");
  await set({ railWide: true });
  await settle();
  unmount();
  await settle();
  assert.equal(sidebarFolded_(), true, "the page left: the sidebar stays folded");
});

test("539:C1 a page that mounts with rail-wide folds the sidebar after its mount, not in its setup", async () => {
  nuxt.states.clear();
  const { unmount } = await mount(Page, { railWide: true }, railSlots);
  await settle();
  assert.equal(sidebarFolded_(), true);
  unmount();
  await settle();
});

test("539:C1 under 1100 px rail-wide folds no sidebar", async () => {
  nuxt.states.clear();
  nuxt.states.set("aside-narrow", { value: true } as never);
  const { unmount } = await mount(Page, { railWide: true }, railSlots);
  await settle();
  assert.equal(sidebarFolded_(), false);
  unmount();
  await settle();
  nuxt.states.clear();
});

test("539:C3 the Director's unfold holds while rail-wide keeps its value; off then on within a tick keeps the fold", async () => {
  nuxt.states.clear();
  const { set, unmount } = await mount(Page, { railWide: true }, railSlots);
  await settle();
  const state = () => nuxt.states.get("sidebar-squeezed")!;
  assert.equal(state().value, true);
  state().value = false;   // the Director unfolds the sidebar
  await settle();
  assert.equal(state().value, false);
  await set({ railWide: true });
  await settle();
  assert.equal(state().value, false, "rail-wide keeps its value: the unfold stands");
  await set({ railWide: false });
  await set({ railWide: true });
  await settle();
  assert.equal(nuxt.states.has("aside-folded") ? nuxt.states.get("aside-folded")!.value : false, false, "nothing remembered");
  unmount();
  await settle();
});

test("539 a change of rail-wide fits again with no resize", async () => {
  roomy(1132);   // 1132 less 56: the 320 px rail leaves 732, the 480 px one 572
  nuxt.states.clear();
  const { set } = await mount(Page, { needs: 720 }, railSlots);
  assert.equal(railFolded(), false, "320 px: room enough");
  await set({ railWide: true });
  assert.equal(railFolded(), true, "480 px: the rail folds for room, though nothing was resized");
  await set({ railWide: false });
  assert.equal(railFolded(), false);
});

test("539:C4 css: the rail's width is one variable, 320 px, 480 px with data-rail-wide only; the column, the popover and the panel read it", () => {
  const css = sheet("page.css");
  assert.match(rule(css, ".page[data-rail]"), /--sk-rail:\s*320px/);
  assert.match(rule(css, ".page[data-rail-wide]"), /--sk-rail:\s*480px/);
  assert.match(rule(css, ".page[data-rail]"), /grid-template-columns:\s*minmax\(0, 1fr\) var\(--sk-rail\)/);
  assert.match(css, /\.page__peek \{[^}]*width:\s*min\(var\(--sk-rail\), 100vw - 24px\)/, "the popover is held in the window");
  assert.match(css, /\.page\[data-rail-wide\] \.page__rail \{[^}]*width:\s*min\(var\(--sk-rail\), 90vw\)/, "the panel under 1100 px");
  assert.match(css, /\.page__rail \{[^}]*width:\s*min\(360px, 90vw\)/, "without the attribute the panel stays as it was");
  assert.equal((css.match(/480px/g) ?? []).length, 1, "the target lives in one place of the CSS");
});

// 532: the window's width, told by the shell in a cookie, decides the fold for room from the page's creation (the server's draw too), before any measure.
const windowWas = (width: number | null, collapsed = false) => {
  nuxt.states.clear();
  if (width) nuxt.states.set("cookie:debussy-width", ref(width));
  nuxt.states.set("cookie:debussy-sidebar-collapsed", ref(collapsed));
};

test("532 with the window's width known, the rail is a gutter at the first draw, before any measure", async () => {
  windowWas(1200);
  const { find } = await mount(Page, { needs: 1156 }, railSlots);
  assert.equal(railFolded(), true);
  assert.ok(find(".page[data-folded]"));
});

test("532 with the window's width unknown, the first draw is what it was: unfolded", async () => {
  windowWas(null);
  await mount(Page, { needs: 1156 }, railSlots);
  assert.equal(railFolded(), false);
});

test("532 the measure corrects a wrong guess", async () => {
  windowWas(1200);
  roomy(2000);
  await mount(Page, { needs: 1156 }, railSlots);
  assert.equal(railFolded(), false);
});

test("532 focus wins over the guess", async () => {
  windowWas(1200);
  await mount(Page, { needs: 1156, focus: false }, railSlots);
  assert.equal(railFolded(), false);
});

test("532 a page folded for room by its guess gives the rail back when its need leaves", async () => {
  windowWas(1200);
  const { set } = await mount(Page, { needs: 1156 }, railSlots);
  assert.equal(railFolded(), true);
  await set({ needs: undefined });
  assert.equal(railFolded(), false);
});

test("532 a sidebar folded for the page's room (`wide`) is a folded sidebar for the guess", async () => {
  windowWas(1200);
  nuxt.states.set("sidebar-squeezed", ref(true));
  await mount(Page, { needs: 1000 }, railSlots);   // 1132 px of page: 732 beside the rail, room enough for 700 not for 1000
  assert.equal(railFolded(), true);
  nuxt.states.set("cookie:debussy-width", ref(1500));
  await mount(Page, { needs: 1000 }, railSlots);   // 1432: 1032 beside the rail
  assert.equal(railFolded(), false);
});

// 532 T3b: a walk (‹ ›) keeps the rail's fold: the page that arrives by `move` takes the fold of the one it replaces, whatever its own `focus` says at the start.
const folding = (squeezed: boolean) => { nuxt.states.clear(); nuxt.states.set("aside-squeezed", ref(squeezed)); };

test("532 a page that arrives by move keeps the fold of the page it replaces, whatever its focus", async () => {
  folding(true);
  await mount(Page, { move: "forward", focus: false }, railSlots);
  assert.equal(railFolded(), true, "the previous card was in focus: this one, opening on the Échange, keeps the gutter");
  folding(false);
  await mount(Page, { move: "back", focus: true }, railSlots);
  assert.equal(railFolded(), false, "the previous card had its rail: this one, opening on an artifact, keeps it");
});

test("532 without a move the request sets the fold back, as before", async () => {
  folding(true);
  await mount(Page, { focus: false }, railSlots);
  assert.equal(railFolded(), false);
  folding(false);
  await mount(Page, { focus: true }, railSlots);
  assert.equal(railFolded(), true);
});

test("532 a focus that changes during a page that arrived by move applies", async () => {
  folding(true);
  const { set } = await mount(Page, { move: "forward", focus: false }, railSlots);
  await set({ focus: true });
  assert.equal(railFolded(), true);
  await set({ focus: false });
  assert.equal(railFolded(), false);
});
