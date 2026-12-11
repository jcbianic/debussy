import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { defineComponent, h, onMounted, ref } from "vue";
import { mount } from "../../../test/mount.ts";
import { provideRailSections, railEscapes, railName, railOutside, railPlace, railRefocus, railStep } from "../../utils/rail.ts";
import Fold from "../base/Fold.vue";

// AppPageRail reads the shell's state (`useAside`), which a presenter's test may not bind: what its template draws is held from its source.
const template = readFileSync(new URL("./PageRail.vue", import.meta.url), "utf8").split("<template>")[1]!;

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
  const nav = template.split('class="page__gutter"')[1]!.split("</nav>")[0]!;
  assert.match(nav, /:aria-label="railName\(s\)"/);
  assert.match(nav, /<UTooltip[^>]*:text="s\.title"[^>]*side:\s*'left'/, "the tooltip, at the left of the icon");
  assert.match(nav, /v-if="s\.flag"[^>]*class="page__dot"[^>]*:data-kind="s\.flag\.kind"/);
  assert.match(nav, /v-else-if="s\.alert"[^>]*class="page__tally"/);
  assert.match(nav, /@keydown/, "the arrows are the nav's own");
});

test("↑ and ↓ go from icon to icon, round; no other key moves", () => {
  assert.deepEqual([railStep("ArrowDown", 0, 3), railStep("ArrowDown", 2, 3), railStep("ArrowUp", 0, 3), railStep("ArrowUp", 2, 3)], [1, 0, 2, 1]);
  assert.equal(railStep("Tab", 1, 3), -1);
});

// The rail's popover: a rail of folds (one holds a draft), its decisions in rail.ts, held through the sections the folds declare.
let rail: ReturnType<typeof provideRailSections>;
const Rail = defineComponent({
  props: { gone: Boolean },
  setup(p) {
    rail = provideRailSections();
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
  const { find, findAll } = await mount(Rail);
  const [a, b] = rail.sections.value;
  assert.equal(find("#peek .fold__body"), null);
  rail.toggle(a!);
  await tick();
  assert.equal(rail.peek.value, a);
  assert.ok(find("#peek .fold__body"), "the body is moved into the popover");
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
  const { find } = await mount(Rail);
  const draft = find("#draft") as HTMLTextAreaElement;
  draft.value = "à moitié écrit";
  rail.toggle(rail.sections.value[0]!);
  await tick();
  assert.equal(find("#draft"), draft);
  assert.equal((find("#peek #draft") as HTMLTextAreaElement).value, "à moitié écrit");
  rail.close();
  await tick();
  assert.equal((find("#rail #draft") as HTMLTextAreaElement).value, "à moitié écrit");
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

test("the gutter's icons carry the popover's aria and the popover is a non-modal dialog named by its head", () => {
  const nav = template.split('class="page__gutter"')[1]!.split("</nav>")[0]!;
  assert.match(nav, /aria-haspopup="dialog"/);
  assert.match(nav, /:aria-expanded="peek === s"/);
  assert.match(nav, /aria-controls="page-rail-peek"/);
  assert.match(nav, /<UTooltip[^>]*:disabled="peek === s"/, "no tooltip on the active icon");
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
