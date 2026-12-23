import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { deliveredFilter } from "../../utils/boardDelivered.ts";
import DeliveredFilters from "./DeliveredFilters.vue";

const NONE = deliveredFilter({});
const options = { theme: [{ value: "Quota", label: "Quota", count: 2 }, { value: "", label: "Sans thème", count: 1 }], type: [{ value: "work", label: "Travail", count: 3 }], parent: [{ value: "none", label: "Sans mère", count: 3 }], release: [] };
const props = (more = {}) => ({ filter: NONE, options, days: [["2026-11-10", 1], ["2026-11-11", 2]] as [string, number][], shown: 3, total: 3, ...more });

test("each option says how many cards it would give, and the bar says shown / delivered", async () => {
  const { find, findAll } = await mount(DeliveredFilters, props({ shown: 2 }));
  assert.deepEqual(findAll("[data-test=delivered-option-theme]").map((e) => e.textContent!.trim()), ["Quota2", "Sans thème1"]);
  assert.match(find("[data-test=delivered-filter-count]")!.textContent!, /2\s*\/\s*3/);
});

test("choosing an option emits the filter with it added; choosing it again takes it off", async () => {
  const { find, emitted, set } = await mount(DeliveredFilters, props());
  (find("[data-test=delivered-option-type]") as HTMLElement).click();
  assert.deepEqual(emitted.change![0], [{ ...NONE, types: ["work"] }]);
  await set({ filter: { ...NONE, types: ["work"] } });
  (find("[data-test=delivered-option-type]") as HTMLElement).click();
  assert.deepEqual(emitted.change![1], [NONE]);
});

test("a click on a day of the histogram chooses that day", async () => {
  const { findAll, emitted } = await mount(DeliveredFilters, props());
  (findAll("[data-test=delivered-day]")[1] as HTMLElement).click();
  assert.deepEqual(emitted.change![0], [{ ...NONE, from: "2026-11-11", to: "2026-11-11" }]);
});

test("a drag from one day to another chooses the range", async () => {
  const { findAll, emitted } = await mount(DeliveredFilters, props());
  const [a, b] = findAll("[data-test=delivered-day]") as [HTMLElement, HTMLElement];
  a.dispatchEvent(new Event("pointerdown", { bubbles: true }));
  b.dispatchEvent(new Event("pointerup", { bubbles: true }));
  assert.deepEqual(emitted.change!.at(-1), [{ ...NONE, from: "2026-11-10", to: "2026-11-11" }]);
});

test("« Effacer » empties every filter, and is there only when one is set", async () => {
  const { find, emitted, set } = await mount(DeliveredFilters, props());
  assert.equal(find("[data-test=delivered-filter-clear]"), null);
  await set({ filter: { ...NONE, themes: ["Quota"], types: ["work"], from: "2026-11-10", to: "2026-11-11" } });
  (find("[data-test=delivered-filter-clear]") as HTMLElement).click();
  assert.deepEqual(emitted.change!.at(-1), [NONE]);
});

const released = [{ value: "v1", label: "v1", count: 2 }, { value: "unreleased", label: "Pas encore publiée", count: 1 }, { value: "none", label: "Sans release", count: 0 }];

test("the release filter is a button until it is opened, which asks to read the releases", async () => {
  const { find, emitted } = await mount(DeliveredFilters, props());
  assert.equal(find("[data-test=delivered-option-release]"), null);
  assert.deepEqual([find("[data-test=delivered-release] legend")!.textContent, find("[data-test=delivered-release-open]")!.textContent], ["Release", "Lire les releases"]);
  (find("[data-test=delivered-release-open]") as HTMLElement).click();
  assert.equal(emitted.lens!.length, 1);
});

test("while the releases are read it says so, and when GitHub did not answer it says that, with no option", async () => {
  const { find, set } = await mount(DeliveredFilters, props({ lens: "reading" }));
  assert.match(find("[data-test=delivered-release-state]")!.textContent!, /Lecture des releases/);
  await set({ lens: "unanswered" });
  assert.match(find("[data-test=delivered-release-state]")!.textContent!, /GitHub n'a pas répondu/);
  assert.equal(find("[data-test=delivered-option-release]"), null);
});

test("once read, the release options come with their counts, and choosing one emits the filter with it", async () => {
  const { find, findAll, emitted } = await mount(DeliveredFilters, props({ lens: "ready", options: { ...options, release: released } }));
  assert.deepEqual(findAll("[data-test=delivered-option-release]").map((e) => e.textContent!.trim()), ["v12", "Pas encore publiée1", "Sans release0"]);
  (find("[data-test=delivered-option-release]") as HTMLElement).click();
  assert.deepEqual(emitted.change![0], [{ ...NONE, releases: ["v1"] }]);
});
