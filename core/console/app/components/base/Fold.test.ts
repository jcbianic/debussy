import { test } from "node:test";
import assert from "node:assert/strict";
import { defineComponent, h, type ComputedRef } from "vue";
import { mount } from "../../../test/mount.ts";
import { provideRailSections, type RailSection } from "../../utils/rail.ts";
import Fold from "./Fold.vue";

test("a section draws its icon, its title and its count, open; its head folds it", async () => {
  const { find } = await mount(Fold, { title: "Métriques", icon: "i-lucide-chart-column", count: 3 });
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

test("a count has a tone and a label of its own when given, and none is drawn without a count", async () => {
  const { find } = await mount(Fold, { title: "En attente", icon: "i-lucide-clock", count: 2, tone: "warn", countLabel: "2 cartes vous attendent" });
  const n = find(".fold__head .num")!;
  assert.deepEqual([n.getAttribute("data-tone"), n.getAttribute("title"), n.getAttribute("aria-label")], ["warn", "2 cartes vous attendent", "2 cartes vous attendent"]);
  const plain = await mount(Fold, { title: "Stats", icon: "i-lucide-chart-column", count: 3 });
  assert.deepEqual([plain.find(".fold__head .num")!.getAttribute("data-tone"), plain.find(".fold__head .num")!.getAttribute("title")], [null, null]);
  const none = await mount(Fold, { title: "En attente", icon: "i-lucide-clock", tone: "warn" });
  assert.equal(none.find(".fold__head .num"), null);
});

test("its meta slot is drawn in the head's bar, and a section without it draws none", async () => {
  const withMeta = await mount(Fold, { title: "skills/", icon: "i-lucide-folder" }, { meta: () => "2 tirés · 1 à tirer" });
  assert.equal(withMeta.find(".fold__head .fold__meta")!.textContent, "2 tirés · 1 à tirer");
  const plain = await mount(Fold, { title: "Stats", icon: "i-lucide-chart-column", count: 3 });
  assert.equal(plain.find(".fold__meta"), null);
});

// A rail of three sections, the middle one drawn only when `middle` is set.
let sections: ComputedRef<RailSection[]>;
const Rail = defineComponent({
  props: { middle: Boolean },
  setup(p) {
    sections = provideRailSections();
    return () => h("div", [
      h(Fold, { title: "Environnement", icon: "i-env" }),
      p.middle ? h(Fold, { title: "Contexte", icon: "i-ctx" }) : null,
      h(Fold, { title: "Métriques", icon: "i-metrics" }),
    ]);
  },
});
const titles = () => sections.value.map((s) => `${s.icon} ${s.title}`);

test("inside a rail each section declares itself, in the order it is drawn, and leaves when it goes", async () => {
  const { set } = await mount(Rail);
  assert.deepEqual(titles(), ["i-env Environnement", "i-metrics Métriques"]);
  await set({ middle: true });   // drawn later, declared last: still in its place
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
