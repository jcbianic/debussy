import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import MarginBar from "./MarginBar.vue";

// 543 ticket 03: the bar of the margin only shows the current thread and says the step asked.
const text = (el: Element | null) => el!.textContent!.replace(/\s+/g, " ").trim();

test("543:C2 before the first thread the bar says how many there are and where to start", async () => {
  const { find } = await mount(MarginBar, { current: -1, count: 10 });
  assert.match(text(find("[data-test=margin-bar-pos]")), /10 fils · › pour le premier/);
});
test("543:C2 otherwise it says which thread of how many", async () => {
  const { find } = await mount(MarginBar, { current: 3, count: 10 });
  assert.equal(text(find("[data-test=margin-bar-pos]")), "Fil 4 sur 10");
});
test("543:C4 ‹ is off at the first thread and › at the last", async () => {
  const first = await mount(MarginBar, { current: 0, count: 3 });
  assert.equal(first.find("[data-test=margin-bar-prev]")!.hasAttribute("disabled"), true);
  assert.equal(first.find("[data-test=margin-bar-next]")!.hasAttribute("disabled"), false);
  const last = await mount(MarginBar, { current: 2, count: 3 });
  assert.equal(last.find("[data-test=margin-bar-next]")!.hasAttribute("disabled"), true);
  assert.equal(last.find("[data-test=margin-bar-prev]")!.hasAttribute("disabled"), false);
});
test("543:C4 before the first thread › is on and ‹ is off", async () => {
  const { find } = await mount(MarginBar, { current: -1, count: 3 });
  assert.equal(find("[data-test=margin-bar-prev]")!.hasAttribute("disabled"), true);
  assert.equal(find("[data-test=margin-bar-next]")!.hasAttribute("disabled"), false);
});
test("543:C4 the buttons say step, forward and back", async () => {
  const { find, emitted } = await mount(MarginBar, { current: 1, count: 3 });
  (find("[data-test=margin-bar-next]") as HTMLElement).click();
  (find("[data-test=margin-bar-prev]") as HTMLElement).click();
  assert.deepEqual(emitted.step!.map((a) => a[0]), [1, -1]);
});
