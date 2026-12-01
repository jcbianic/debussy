import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Feature from "./Feature.vue";

const feature = (progress: Record<string, number> = {}) =>
  ({ key: "feature:3", title: "Planifier", destination: "Le Directeur trie sans créer de carte.", horizon: "now", intakes: [], progress: { total: 5, done: 3, failed: 0, working: 1, to_arm: 1, ...progress } });

test("a feature says its title, its destination and its progress in intakes: « 3/5 finies, 1 en cours »", async () => {
  const { find } = await mount(Feature, { feature: feature() });
  const text = find("[data-test=plan-feature]")!.textContent ?? "";
  assert.match(text, /Planifier/);
  assert.match(text, /Le Directeur trie sans créer de carte/);
  assert.match(find("[data-test=plan-feature-progress]")!.textContent ?? "", /3\/5 finies, 1 en cours/);
  assert.doesNotMatch(text, /feature:3/);   // no emitted key is shown
});

test("a feature with nothing in it says so, and one with failures says them", async () => {
  const empty = await mount(Feature, { feature: feature({ total: 0, done: 0, working: 0, to_arm: 0 }) });
  assert.match(empty.find("[data-test=plan-feature-progress]")!.textContent ?? "", /Aucune entrée/);
  const failed = await mount(Feature, { feature: feature({ failed: 2 }) });
  assert.match(failed.find("[data-test=plan-feature-progress]")!.textContent ?? "", /3\/5 finies, 1 en cours, 2 échouées/);
});

test("a feature is dragged by its key and opens its own page", async () => {
  const { find } = await mount(Feature, { feature: feature() });
  const el = find("[data-test=plan-feature]") as HTMLElement;
  assert.equal(el.getAttribute("draggable"), "true");
  let carried = "";
  const start = new Event("dragstart", { bubbles: true });
  Object.assign(start, { dataTransfer: { setData: (_: string, v: string) => { carried = v; } } });
  el.dispatchEvent(start);
  assert.equal(carried, "feature:3");
  assert.equal(find("[data-test=plan-feature-open]")!.getAttribute("href"), "/plan/features/3");
});
