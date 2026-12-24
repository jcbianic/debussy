import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createSSRApp, defineComponent, h, onMounted, ref } from "vue";
import { renderToString } from "vue/server-renderer";
import { i18n } from "../../../test/i18n.ts";
import { mount } from "../../../test/mount.ts";
import { nuxt } from "../../../test/nuxt.ts";
import { asideFocus, useAside } from "../../composables/useShell.ts";
import { provideRailSections, railEscapes, railName, railOutside, railPlace, railRefocus, railStep } from "../../utils/rail.ts";
import Fold from "../base/Fold.vue";
import Page from "./Page.vue";

// What the rail's template and its gutter's draw is held from their source; what it does, on the rail itself in a page (`paged`).
const [template, gutter] = ["./PageRail.vue", "./PageGutter.vue"].map((file) => readFileSync(new URL(file, import.meta.url), "utf8").split("<template>")[1]!) as [string, string];

test("the rail's label names its aside; it is drawn in its head only as a panel, under 1100 px, where it is the panel's title", () => {
  assert.match(template, /<aside [^>]*:aria-label="label"/, "the aside is named by the label");
  const head = template.split('<div class="page__rail-head">')[1]!.split("</div>")[0]!;
  assert.match(head, /<b v-if="aside\.narrow\.value" class="page__rail-title"[^>]*>\{\{\s*label\s*\}\}<\/b>/, "a panel says its title");
  assert.equal(head.match(/\{\{\s*label\s*\}\}/g)!.length, 1);
});

test("a gutter icon is named in full: the title and its state, the flag before the alert, or the title alone", () => {
  assert.equal(railName({ title: "Conversations", flag: { kind: "awaits", label: "1 attend" } }), "Conversations · 1 attend");
  assert.equal(railName({ title: "Cibles", alert: { count: 1, label: "1 dépassée" } }), "Cibles · 1 dépassée");
  assert.equal(railName({ title: "Coût" }), "Coût");
});

test("the gutter draws a dot per flag and a count per alert, with the icon's full name, and nothing else of the section", () => {
  assert.match(gutter, /:aria-label="railName\(s\)"/);
  assert.match(gutter, /<UTooltip[^>]*:text="s\.title"[^>]*side:\s*'left'/, "the tooltip, at the left of the icon");
  assert.match(gutter, /v-if="s\.flag"[^>]*class="page__dot"[^>]*:data-kind="s\.flag\.kind"/);
  assert.match(gutter, /v-else-if="s\.alert"[^>]*class="page__tally"/);
  assert.match(template, /<AppPageGutter[^>]*@keydown="step"/, "the arrows are the nav's own");
});

test("↑ and ↓ go from icon to icon, round; no other key moves", () => {
  assert.deepEqual([railStep("ArrowDown", 0, 3), railStep("ArrowDown", 2, 3), railStep("ArrowUp", 0, 3), railStep("ArrowUp", 2, 3)], [1, 0, 2, 1]);
  assert.equal(railStep("Tab", 1, 3), -1);
});

let rail: ReturnType<typeof provideRailSections>;
const Rail = defineComponent({
  props: { gone: Boolean, folded: Boolean },
  setup(p) {
    rail = provideRailSections(() => !p.folded);
    const into = ref<HTMLElement | null>(null);
    onMounted(() => { rail.into.value = into.value; });
    return () => h("div", [
      h("div", { id: "peek", ref: into }),
      h("div", { id: "rail" }, [
        h(Fold, { name: "test-a", title: "A", icon: "i-a", open: false }, { default: () => h("textarea", { id: "draft" }) }),
        p.gone ? null : h(Fold, { name: "test-b", title: "B", icon: "i-b" }, { default: () => h("p", "corps B") }),
      ]),
    ]);
  },
});
const tick = () => new Promise((r) => setTimeout(r));

test("an icon opens its section alone, open, in the popover; the same icon closes it and another one replaces it", async () => {
  const { find, findAll } = await mount(Rail, { folded: true });
  const [a, b] = rail.sections.value;
  assert.equal(findAll(".fold__body").length, 0, "a folded rail makes nothing of what its sections hold");
  rail.toggle(a!);
  await tick();
  assert.equal(rail.peek.value, a);
  assert.ok(find("#peek .fold__body"), "the body is made, and moved into the popover");
  assert.equal(findAll(".fold__body").length, 1, "that of the section asked for alone");
  assert.notEqual((find("#peek .fold__body") as HTMLElement).style.display, "none", "open though it was folded in the rail");
  rail.toggle(b!);
  await tick();
  assert.equal(rail.peek.value, b);
  assert.equal(findAll("#peek .fold__body").length, 1, "one at a time");
  rail.toggle(b!);
  assert.equal(rail.peek.value, null);
  await tick();
  assert.equal(find("#peek .fold__body"), null, "the body goes back to its section");
  assert.ok(find("#rail [data-test=test-a] .fold__body"));
});

test("a draft survives the popover: the same element is moved, not copied", async () => {
  const { find, set } = await mount(Rail, { folded: true });
  const a = rail.sections.value[0]!;
  rail.toggle(a);
  await tick();
  const draft = find("#peek #draft") as HTMLTextAreaElement;
  draft.value = "à moitié écrit";
  rail.close();
  await tick();
  assert.ok(find("#rail #draft") === draft);
  await set({ folded: false });
  rail.toggle(a);
  await tick();
  assert.ok(find("#peek #draft") === draft && draft.value === "à moitié écrit");
});

test("a rail that unfolds, or its panel that opens, makes what its open sections hold, and one that folds again keeps it", async () => {
  const { find, findAll, set } = await mount(Rail, { folded: true });
  assert.equal(findAll(".fold__body").length, 0);
  await set({ folded: false });
  const b = find("[data-test=test-b] .fold__body");
  assert.ok(b);
  assert.equal(findAll(".fold__body").length, 1, "not of the one that is closed");
  await set({ folded: true });
  assert.ok(find("[data-test=test-b] .fold__body") === b);
});

test("the section shown going away closes the popover", async () => {
  const { set } = await mount(Rail);
  rail.toggle(rail.sections.value[1]!);
  assert.equal(rail.peek.value?.title, "B");
  await set({ gone: true });
  assert.equal(rail.peek.value, null);
});

test("Escape closes unless a section took it; a press outside closes, a press inside does not; the focus returns unless it went elsewhere", () => {
  assert.equal(railEscapes({ key: "Escape", defaultPrevented: false }), true);
  assert.equal(railEscapes({ key: "Escape", defaultPrevented: true }), false);
  assert.equal(railEscapes({ key: "a", defaultPrevented: false }), false);
  const pop = document.createElement("div"), inner = document.createElement("button"), out = document.createElement("input");
  pop.append(inner);
  document.body.append(pop, out);
  assert.equal(railOutside(inner, pop), false);
  assert.equal(railOutside(out, pop), true);
  assert.equal(railRefocus(inner, pop, document.body), true, "it was in the popover");
  assert.equal(railRefocus(document.body, pop, document.body), true, "nowhere");
  assert.equal(railRefocus(null, pop, document.body), true);
  assert.equal(railRefocus(out, pop, document.body), false, "a click outside took it: not stolen");
  pop.remove(); out.remove();
});

test("the popover is placed at the left of its icon, its top on the icon's, held in the window, and it scrolls alone past it", () => {
  const win = { width: 1440, height: 900 };
  assert.deepEqual(railPlace({ left: 1400, top: 200 }, { width: 320, height: 300 }, win), { left: 1070, top: 200, maxHeight: 876 });
  assert.equal(railPlace({ left: 1400, top: 800 }, { width: 320, height: 300 }, win).top, 588, "held above the bottom margin");
  assert.equal(railPlace({ left: 100, top: 0 }, { width: 320, height: 300 }, win).left, 12);
  assert.equal(railPlace({ left: 1400, top: 0 }, { width: 320, height: 2000 }, win).maxHeight, 876);
});

// The rail itself, in a page whose focus folds it.
const section = (name: string, icon: string, held: string) => h(Fold, { name, title: name.toUpperCase(), icon }, { default: () => h("p", held) });
const paged = (props: Record<string, unknown>) => { nuxt.states.clear(); return mount(Page, props, { default: () => h("p", "main"), rail: () => [section("test-a", "i-a", "corps A"), section("test-b", "i-b", "corps B")] }); };

test("a page whose rail is folded draws its icons alone; an icon makes its section in the popover, and the rail unfolded makes the others", async () => {
  const { find, findAll } = await paged({ focus: true });
  assert.deepEqual(findAll(".page__icon").map((b) => b.getAttribute("aria-label")), ["TEST-A", "TEST-B"]);
  assert.equal(findAll(".fold__body").length, 0);
  (findAll(".page__icon")[1] as HTMLElement).click();
  await tick();
  assert.deepEqual(findAll(".fold__body").map((b) => b.textContent), ["corps B"]);
  assert.ok(find("#page-rail-peek .fold__body"));
  asideFocus(useAside());
  await tick();
  assert.deepEqual(findAll("#page-rail .fold > .fold__body").map((b) => b.textContent), ["corps A", "corps B"], "each in its section, the popover closed");
});

test("the server draws the icons of a folded rail, each section's, and the page hydrates onto them as they are", async () => {
  nuxt.states.clear();
  const page = () => createSSRApp({ render: () => h(Page, { focus: true }, { default: () => h("p", "main"), rail: () => [section("test-a", "i-a", "corps A"), section("test-b", "i-b", "corps B")] }) }).use(i18n);
  const el = document.createElement("div");
  el.innerHTML = await renderToString(page());
  const icons = () => [...el.querySelectorAll(".page__icon")].map((b) => b.getAttribute("aria-label"));
  assert.deepEqual(icons(), ["TEST-A", "TEST-B"]);
  nuxt.states.clear();
  const said: unknown[] = [], { warn, error } = console, app = page();
  console.warn = console.error = (...a: unknown[]) => { said.push(a[0]); };
  try { app.mount(el); await tick(); } finally { Object.assign(console, { warn, error }); }
  assert.deepEqual([icons(), said.filter((x) => String(x).includes("ydration"))], [["TEST-A", "TEST-B"], []]);
  app.unmount();
});

test("a page that is left makes nothing more, whatever the page that arrives does of the rail; one that does not arrive after all gives it back", async () => {
  const { findAll } = await paged({ focus: true });
  const arriving = await mount(Page, { focus: true }, { default: () => h("p", "main"), rail: () => section("test-c", "i-c", "corps C") });
  asideFocus(useAside());   // the rail of the one that arrives, while the one it replaces is still shown
  await tick();
  assert.deepEqual([findAll(".fold__body").length, arriving.findAll(".fold__body").length], [0, 1]);
  arriving.unmount();
  await tick();
  assert.deepEqual(findAll(".fold__body").map((b) => b.textContent), ["corps A", "corps B"]);
});

test("the popover is placed again as what it holds grows: a section reads once it is made, and its popover stays in the window", async () => {
  const was = Object.getOwnPropertyDescriptor(globalThis, "ResizeObserver");
  let grow = () => {};
  let height = 100;
  Object.defineProperty(globalThis, "ResizeObserver", { configurable: true, writable: true, value: class { said: () => void; constructor(said: () => void) { this.said = said; } observe(el: Element) { if (el.id === "page-rail-peek") grow = this.said; } disconnect() {} } });
  try {
    const { find } = await paged({ focus: true });
    const icon = find(".page__icon") as HTMLElement, popover = find("#page-rail-peek") as HTMLElement;
    icon.getBoundingClientRect = () => ({ left: 1000, top: innerHeight - 60 }) as DOMRect;
    Object.defineProperty(popover, "offsetHeight", { get: () => height });
    icon.click();
    await tick();
    assert.equal(popover.style.top, `${innerHeight - 12 - 100}px`);
    height = 300;
    grow();
    assert.equal(popover.style.top, `${innerHeight - 12 - 300}px`);
  } finally { if (was) Object.defineProperty(globalThis, "ResizeObserver", was); else Reflect.deleteProperty(globalThis, "ResizeObserver"); }
});

test("the gutter's icons carry the popover's aria and the popover is a non-modal dialog named by its head", () => {
  assert.match(gutter, /aria-haspopup="dialog"/);
  assert.match(gutter, /:aria-expanded="peeked\(s\)"/);
  assert.match(gutter, /aria-controls="page-rail-peek"/);
  assert.match(gutter, /<UTooltip[^>]*:disabled="peeked\(s\)"/, "no tooltip on the active icon");
  assert.match(template, /id="page-rail-peek"[^>]*popover="manual"[^>]*role="dialog"[^>]*aria-labelledby="page-rail-peek-title"/);
  assert.match(template, /id="page-rail-peek-title"[^>]*tabindex="-1"/);
  assert.match(template, /\$t\('shell\.rail\.closePeek'\)/);
  const script = readFileSync(new URL("./PageRail.vue", import.meta.url), "utf8").split("<template>")[0]!;
  assert.match(script, /showPopover\?\.\(\)/, "optional: some environments have none");
  assert.doesNotMatch(script, /aside\.folded\.value = false|aside\.squeezed\.value = false|asideToggle/, "no icon unfolds the rail");
});

test("459 the rail shows the section a page asks for by its name: in the popover of a folded rail, open in an unfolded one, nowhere for an unknown name", async () => {
  await mount(Rail);
  const [a, b] = rail.sections.value;
  assert.equal(rail.show("test-a", { narrow: false, folded: true }), "peek");
  assert.equal(rail.peek.value, a);
  assert.equal(a!.open.value, true, "the section is open, as an icon leaves it");
  assert.equal(rail.show("test-a", { narrow: false, folded: true }), "peek");
  assert.equal(rail.peek.value, a, "asking again keeps it shown: it is a request, not a toggle");
  assert.equal(rail.show("test-b", { narrow: false, folded: false }), "open");
  assert.equal(rail.peek.value, a, "an unfolded rail has no popover to change");
  assert.equal(b!.open.value, true);
  assert.equal(rail.show("test-b", { narrow: true, folded: false }), "panel");
  assert.equal(rail.show("nope", { narrow: false, folded: true }), "none");
  assert.equal(rail.show("test-a", { narrow: true, folded: true }), "panel", "narrow wins over a folded column");
  assert.equal(rail.peek.value, a, "the panel is the layout's: the popover is not touched");
  assert.equal(rail.peek.value, a);
});

test("459 AppPageRail answers asideShow: the panel opens, the section comes into view", () => {
  const script = readFileSync(new URL("./PageRail.vue", import.meta.url), "utf8").split("<template>")[0]!;
  assert.match(script, /watch\(\(\) => aside\.show\.value/);
  assert.match(script, /rail\.show\(/);
  assert.match(script, /aside\.open\.value = true/);
});
