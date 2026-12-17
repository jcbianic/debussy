import { test } from "node:test";
import { h } from "vue";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import WalkthroughBar from "./WalkthroughBar.vue";

const steps = [{ title: "Le tri", outdated: false, validated: true }, { title: "Les tests", outdated: true, validated: false }, { title: "La doc", outdated: false, validated: false }];
const props = (at: number) => ({ steps, at });

test("458:C11 the bar says the step read, n/N, and its title", async () => {
  const { find } = await mount(WalkthroughBar, props(1));
  assert.match(find("[data-test=walk-bar-rank]")!.textContent!, /2\s*\/\s*3/);
  assert.equal(find("[data-test=walk-bar-title]")!.textContent!.trim(), "Les tests");
});

test("527:C4 one pill per step, a link to its id, with its state and the one read", async () => {
  const { findAll, find } = await mount(WalkthroughBar, props(1));
  const pills = findAll("[data-test=walk-bar-pill]");
  assert.deepEqual(pills.map((i) => i.getAttribute("href")?.split("#")[1]), ["etape-1", "etape-2", "etape-3"]);
  assert.deepEqual(pills.map((i) => i.getAttribute("aria-current")), [null, "step", null]);
  assert.deepEqual(pills.map((i) => i.getAttribute("data-state")), ["validated", "outdated", null]);
  assert.equal(find("[data-test=walk-menu]"), null, "the pills replace the menu");
});

test("527:C4 the bar counts the steps validated, then says the visit is", async () => {
  const some = await mount(WalkthroughBar, props(0));
  assert.match(some.find("[data-test=walk-bar-count]")!.textContent!, /1 \/ 3 validées/);
  const all = await mount(WalkthroughBar, { steps: steps.map((s) => ({ ...s, validated: true, outdated: false })), at: 0 });
  assert.match(all.find("[data-test=walk-bar-count]")!.textContent!, /Visite validée/);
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

test("527:C5 the basket counts the comments of the review and sends them all; it waits while there are none or while it sends", async () => {
  const none = await mount(WalkthroughBar, props(0));
  assert.equal((none.find("[data-test=walk-bar-basket]") as HTMLButtonElement).disabled, true);
  const some = await mount(WalkthroughBar, { ...props(0), queued: 3 });
  const basket = some.find("[data-test=walk-bar-basket]") as HTMLButtonElement;
  assert.match(basket.textContent!, /3/);
  basket.click();
  assert.equal(some.emitted.send?.length, 1);
  const busy = await mount(WalkthroughBar, { ...props(0), queued: 3, sending: true });
  assert.equal((busy.find("[data-test=walk-bar-basket]") as HTMLButtonElement).disabled, true);
});

test("545:C11 the slot `publish` is drawn in the bar, after the basket of the review", async () => {
  const { find } = await mount(WalkthroughBar, props(0), { publish: () => h("i", { "data-test": "slotted" }) });
  const basket = find("[data-test=walk-bar-basket]")!;
  assert.equal(basket.nextElementSibling?.getAttribute("data-test"), "slotted");
});

test("549:C12 a click on a pill asks for its step, without following the link", async () => {
  const { findAll, emitted } = await mount(WalkthroughBar, props(0));
  const click = new MouseEvent("click", { bubbles: true, cancelable: true });
  findAll("[data-test=walk-bar-pill]")[2]!.dispatchEvent(click);
  assert.deepEqual(emitted.go, [[2]]);
  assert.equal(click.defaultPrevented, true);
});

test("560:C5 the slot `finish` stands in for the basket, which is its default", async () => {
  const none = await mount(WalkthroughBar, { ...props(0), queued: 2 });
  assert.ok(none.find("[data-test=walk-bar-basket]"));
  const { find } = await mount(WalkthroughBar, { ...props(0), queued: 2 }, { finish: () => h("i", { "data-test": "slotted" }) });
  assert.equal(find("[data-test=walk-bar-basket]"), null);
  assert.ok(find("[data-test=slotted]"));
});
