import { test } from "node:test";
import { readFileSync } from "node:fs";
import assert from "node:assert/strict";
import { defineComponent, h, type ComputedRef } from "vue";
import { mount } from "../../../test/mount.ts";
import { provideRailSections, type RailSection } from "../../utils/rail.ts";
import Fold from "./Fold.vue";

test("a section draws its icon, its title and its count, open; its head folds it", async () => {
  const { find } = await mount(Fold, { name: "test-metrics", title: "Métriques", icon: "i-lucide-chart-column", count: 3 });
  assert.equal(find(".fold__icon")!.getAttribute("data-icon"), "i-lucide-chart-column");
  assert.equal(find(".fold__title")!.textContent, "Métriques");
  assert.equal(find(".fold__head .num")!.textContent, "3");
  const head = find(".fold__head") as HTMLButtonElement;
  assert.equal(head.getAttribute("aria-expanded"), "true");
  head.click();
  await new Promise((r) => setTimeout(r));
  assert.equal(head.getAttribute("aria-expanded"), "false");
  assert.equal((find(".fold__body") as HTMLElement).style.display, "none");
});

test("a section is known by its name, which the section carries as its data-test", async () => {
  const { find } = await mount(Fold, { name: "card-rail-cost", title: "Coût", icon: "i-lucide-coins" });
  assert.equal(find("section.fold")!.getAttribute("data-test"), "card-rail-cost");
  // A section drawn without its name does not typecheck (`pnpm typecheck` holds it: `h` reads the props Fold requires).
  // @ts-expect-error `name` is required
  h(Fold, { title: "Sans nom", icon: "i-lucide-coins" });
});

test("a count has a tone and a label of its own when given, and none is drawn without a count", async () => {
  const { find } = await mount(Fold, { name: "test-waiting", title: "En attente", icon: "i-lucide-clock", count: 2, tone: "warn", countLabel: "2 cartes vous attendent" });
  const n = find(".fold__head .num")!;
  assert.deepEqual([n.getAttribute("data-tone"), n.getAttribute("title"), n.getAttribute("aria-label")], ["warn", "2 cartes vous attendent", "2 cartes vous attendent"]);
  const plain = await mount(Fold, { name: "test-stats", title: "Stats", icon: "i-lucide-chart-column", count: 3 });
  assert.deepEqual([plain.find(".fold__head .num")!.getAttribute("data-tone"), plain.find(".fold__head .num")!.getAttribute("title")], [null, null]);
  const none = await mount(Fold, { name: "test-waiting", title: "En attente", icon: "i-lucide-clock", tone: "warn" });
  assert.equal(none.find(".fold__head .num"), null);
});

test("its meta slot is drawn in the head's bar, and a section without it draws none", async () => {
  const withMeta = await mount(Fold, { title: "skills/", icon: "i-lucide-folder" }, { meta: () => "2 tirés · 1 à tirer" });
  assert.equal(withMeta.find(".fold__head .fold__meta")!.textContent, "2 tirés · 1 à tirer");
  const plain = await mount(Fold, { title: "Stats", icon: "i-lucide-chart-column", count: 3 });
  assert.equal(plain.find(".fold__meta"), null);
});

test("its content is made the first time it opens, then kept: what is typed in it stays", async () => {
  let made = 0;
  const Body = defineComponent({ setup() { made++; return () => h("textarea", { id: "draft" }); } });
  const { find } = await mount(defineComponent({ setup: () => () => h(Fold, { name: "test-raw", title: "Brut", icon: "i-raw", open: false }, { default: () => h(Body) }) }));
  const press = async () => { (find(".fold__head") as HTMLElement).click(); await new Promise((r) => setTimeout(r)); };
  assert.deepEqual([made, !!find(".fold__body")], [0, false]);
  await press();
  const draft = find("#draft") as HTMLTextAreaElement;
  draft.value = "à moitié écrit";
  await press();
  assert.equal((find(".fold__body") as HTMLElement).style.display, "none");
  await press();
  assert.ok(find("#draft") === draft && draft.value === "à moitié écrit");
  assert.equal(made, 1);
});

let sections: ComputedRef<RailSection[]>;
const Rail = defineComponent({
  props: { middle: Boolean },
  setup(p) {
    sections = provideRailSections(() => true).sections;
    return () => h("div", [
      h(Fold, { name: "test-env", title: "Environnement", icon: "i-env" }),
      p.middle ? h(Fold, { name: "test-ctx", title: "Contexte", icon: "i-ctx" }) : null,
      h(Fold, { name: "test-metrics", title: "Métriques", icon: "i-metrics" }),
    ]);
  },
});
const titles = () => sections.value.map((s) => `${s.icon} ${s.title}`);

test("inside a rail each section declares itself, in the order it is drawn, and leaves when it goes", async () => {
  const { set } = await mount(Rail);
  assert.deepEqual(titles(), ["i-env Environnement", "i-metrics Métriques"]);
  await set({ middle: true });
  assert.deepEqual(titles(), ["i-env Environnement", "i-ctx Contexte", "i-metrics Métriques"]);
  await set({ middle: false });
  assert.deepEqual(titles(), ["i-env Environnement", "i-metrics Métriques"]);
});

test("the rail opens a section through what it declared, and reaches its element", async () => {
  const { findAll } = await mount(Rail);
  const metrics = sections.value[1]!;
  metrics.open.value = false;
  await new Promise((r) => setTimeout(r));
  assert.equal(findAll(".fold__head")[1]!.getAttribute("aria-expanded"), "false");
  metrics.open.value = true;
  await new Promise((r) => setTimeout(r));
  assert.equal(findAll(".fold__head")[1]!.getAttribute("aria-expanded"), "true");
  assert.equal(metrics.el.value, findAll(".fold")[1]);
});

test("a section declares its count to the rail, which a folded rail draws on its icon", async () => {
  const { set } = await mount(Rail);
  const metrics = sections.value[1]!;
  assert.equal(metrics.alert, undefined);
  const counted = await mount(defineComponent({ setup() { sections = provideRailSections(() => true).sections; return () => h(Fold, { name: "test-feedback", title: "Tampon", icon: "i-fb", count: 3, tone: "active" }); } }));
  await new Promise((r) => setTimeout(r));
  assert.equal(sections.value[0]!.alert?.count, 3);
  counted.unmount();
  await set({ middle: false });
});

test("the chevron comes after the title and the count, and turns by CSS: the head takes the grammar of the page's lines", async () => {
  const { find } = await mount(Fold, { name: "test-chev", title: "Stats", icon: "i-lucide-chart-column", count: 3 });
  const head = find(".fold__head")!;
  const order = [...head.children].map((c) => c.className.toString() + c.tagName);
  assert.ok(head.querySelector(".fold__chevron"), "a chevron");
  assert.equal(head.querySelectorAll(".fold__chevron").length, 1, "one chevron, not two swapped");
  assert.ok(head.lastElementChild!.classList.contains("fold__chevron"), order.join(" "));
  const css = readFileSync(new URL("../../assets/css/components/base.css", import.meta.url), "utf8").replace(/\/\*[\s\S]*?\*\//g, "");
  const rule = css.match(/^\.fold__head\s*\{([^}]*)\}/m)?.[1] ?? "";
  assert.doesNotMatch(rule, /--sk-font-label|--sk-label-tracking/);
  assert.match(rule, /min-height:\s*40px/);
});

test("a section declares its flag and its alert count to the rail, but not a count that has no tone", async () => {
  const flag = { kind: "awaits" as const, label: "1 attend" };
  const alert = defineComponent({
    setup() {
      sections = provideRailSections(() => true).sections;
      return () => h("div", [
        h(Fold, { name: "test-a", title: "Conversations", icon: "i-a", count: 2, flag }),
        h(Fold, { name: "test-b", title: "Cibles", icon: "i-b", count: 1, tone: "warn", countLabel: "1 dépassée" }),
        h(Fold, { name: "test-c", title: "Demandes", icon: "i-c", count: 4 }),
        h(Fold, { name: "test-d", title: "Attente", icon: "i-d", count: 3, tone: "warn" }),
      ]);
    },
  });
  await mount(alert);
  const [a, b, c, d] = sections.value;
  assert.deepEqual(a!.flag, flag);
  assert.equal(a!.alert, undefined, "an inventory count is not an alert");
  assert.deepEqual(b!.alert, { count: 1, label: "1 dépassée" });
  assert.equal(c!.alert, undefined);
  assert.deepEqual(d!.alert, { count: 3, label: "3" }, "the label is the count when none is given");
});

test("a flag is drawn in the head, before the count", async () => {
  const { find } = await mount(Fold, { name: "test-flag", title: "Conversations", icon: "i-lucide-message-circle", count: 2, flag: { kind: "new", label: "nouveau" } });
  const f = find(".fold__head [data-test=fold-flag]")!;
  assert.equal(f.textContent, "nouveau");
  assert.equal(f.getAttribute("data-kind"), "new");
  assert.ok(f.compareDocumentPosition(find(".fold__head .num")!) & 4, "before the count");
  assert.equal((await mount(Fold, { name: "test-noflag", title: "X", icon: "i-x" })).find("[data-test=fold-flag]"), null);
});
