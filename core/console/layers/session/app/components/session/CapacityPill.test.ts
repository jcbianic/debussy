import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import CapacityPill from "./CapacityPill.vue";

const cap = (over: object = {}) => ({ running: 3, cap: 4, waiting: 0, paused: false, budget_usd: null, period: "day", spent: 0, budget_held: false, ...over });
const ceilings = (over: object = {}) => ({ cap: 4, cap_source: "default", cap_min: 1, cap_max: 8, budget_usd: null, period: "day", spent: 0, budget_min: 0.01, ...over });
const base = { capacity: cap(), ceilings: ceilings(), busy: false, error: "" };

test("it shows the runs over the cap, and what waits only when something does", async () => {
  const { find, set } = await mount(CapacityPill, base);
  assert.equal(find("[data-test=capacity-pill-ratio]")!.textContent, "3/4");
  assert.equal(find("[data-test=capacity-pill-waiting]"), null);
  assert.equal(find("[data-test=capacity-pill]")!.getAttribute("data-tone"), "ok");
  await set({ capacity: cap({ running: 4, waiting: 2 }) });
  assert.equal(find("[data-test=capacity-pill-waiting]")!.textContent, "+2");
  assert.equal(find("[data-test=capacity-pill]")!.getAttribute("data-tone"), "warn");
  await set({ capacity: cap({ budget_held: true }) });
  assert.equal(find("[data-test=capacity-pill]")!.getAttribute("data-tone"), "bad");
});

test("nothing before a first reading", async () => {
  const { find } = await mount(CapacityPill, { ...base, capacity: null });
  assert.equal(find("[data-test=capacity-pill]"), null);
});

test("its popover says the fill, sets the cap one at a time within the bounds, and hands it back to the environment", async () => {
  const { find, emitted, set } = await mount(CapacityPill, { ...base, capacity: cap({ running: 2, waiting: 1 }), ceilings: ceilings({ cap_source: "ledger" }) });
  assert.equal(find(".capacity-pop__fill")!.getAttribute("width"), "50");
  assert.match(find("[data-test=capacity-pop-said]")!.textContent!, /2 en cours sur 4 à la fois · 1 en attente/);
  assert.match(find("[data-test=capacity-source]")!.textContent!, /réglé ici/);
  (find("[data-test=capacity-more]") as HTMLElement).click();
  (find("[data-test=capacity-less]") as HTMLElement).click();
  (find("[data-test=capacity-reset]") as HTMLElement).click();
  assert.deepEqual(emitted.set, [[5], [3]]);
  assert.equal(emitted.reset?.length, 1);
  assert.equal(find("[data-test=capacity-link]")!.getAttribute("href"), "/observability/sessions");
  await set({ ceilings: ceilings({ cap: 8 }) });
  assert.equal(find("[data-test=capacity-more]")!.hasAttribute("disabled"), true);
  assert.equal(find("[data-test=capacity-reset]"), null);
  await set({ error: "refusé" });
  assert.match(find("[data-test=capacity-error]")!.textContent!, /refusé/);
});

test("its popover says what holds the sessions back", async () => {
  const { find, set } = await mount(CapacityPill, { ...base, capacity: cap({ budget_held: true }) });
  assert.notEqual(find("[data-test=capacity-pop-held]"), null);
  await set({ capacity: cap({ paused: true }) });
  assert.match(find("[data-test=capacity-pop-paused]")!.textContent!, /pause/);
});
