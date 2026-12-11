import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import WalkthroughBar from "./WalkthroughBar.vue";

const steps = [{ title: "Le tri", outdated: false }, { title: "Les tests", outdated: true }, { title: "La doc", outdated: false }];
const props = (at: number) => ({ steps, at });

test("458:C11 the bar says the step read, n/N, and its title", async () => {
  const { find } = await mount(WalkthroughBar, props(1));
  assert.match(find("[data-test=walk-bar-rank]")!.textContent!, /2\s*\/\s*3/);
  assert.equal(find("[data-test=walk-bar-title]")!.textContent!.trim(), "Les tests");
});

test("458:C11 the menu lists the steps, marks the one read and the outdated ones, each a link to its id", async () => {
  const { findAll } = await mount(WalkthroughBar, props(1));
  const items = findAll("[data-test=walk-menu-item]");
  assert.deepEqual(items.map((i) => ["Le tri", "Les tests", "La doc"].some((t, j) => i.textContent!.includes(t) && items.indexOf(i) === j)), [true, true, true]);
  assert.deepEqual(items.map((i) => i.getAttribute("aria-current")), [null, "step", null]);
  assert.deepEqual(items.map((i) => i.hasAttribute("data-outdated")), [false, true, false]);
  assert.deepEqual(items.map((i) => i.getAttribute("href")?.split("#")[1]), ["etape-1", "etape-2", "etape-3"]);
});

test("458:C11 ← is disabled on the first step and → on the last", async () => {
  const first = await mount(WalkthroughBar, props(0));
  assert.equal(first.find("[data-test=walk-prev]")!.hasAttribute("disabled"), true);
  assert.equal(first.find("[data-test=walk-next]")!.hasAttribute("disabled"), false);
  const last = await mount(WalkthroughBar, props(2));
  assert.equal(last.find("[data-test=walk-prev]")!.hasAttribute("disabled"), false);
  assert.equal(last.find("[data-test=walk-next]")!.hasAttribute("disabled"), true);
});

test("458:C11 a click on ← or → asks for the step beside", async () => {
  const { find, emitted } = await mount(WalkthroughBar, props(1));
  (find("[data-test=walk-next]") as HTMLElement).click();
  (find("[data-test=walk-prev]") as HTMLElement).click();
  assert.deepEqual(emitted.go, [[2], [0]]);
});
