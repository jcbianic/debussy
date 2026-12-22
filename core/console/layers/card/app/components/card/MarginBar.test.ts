import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import MarginBar from "./MarginBar.vue";

const text = (el: Element | null) => el!.textContent!.replace(/\s+/g, " ").trim();

test("543:C2 before the first thread the bar says how many there are", async () => {
  const { find } = await mount(MarginBar, { current: -1, count: 10 });
  assert.equal(text(find("[data-test=margin-bar-pos]")), "10 fils");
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
test("627 the bar says what is to decide and what waits, the whole sentence on hover, before the thread", async () => {
  const { find, findAll } = await mount(MarginBar, { current: 3, count: 10, waiting: 2, tally: { total: 3, open: 1 } });
  assert.equal(text(find("[data-test=source-tally] .source__margin-word")), "1 à trancher");
  assert.equal(find("[data-test=source-tally]")!.getAttribute("title"), "3 propositions · 1 à trancher");
  assert.equal(text(find("[data-test=source-waiting] .source__margin-word")), "2 en attente");
  assert.deepEqual(findAll(".source__margin-n").map((e) => text(e)), ["1", "2"], "where the words have no room, an icon and the number stand for them");
  assert.deepEqual(findAll("[data-test=source-tally], [data-test=source-waiting], [data-test=margin-bar-pos]").map((e) => e.getAttribute("data-test")), ["source-tally", "source-waiting", "margin-bar-pos"]);
});
test("627 a count and no thread: the counts alone, with no ‹ ›", async () => {
  const { find } = await mount(MarginBar, { current: -1, count: 0, waiting: 1, tally: { total: 0, open: 0 } });
  assert.equal(text(find("[data-test=source-waiting] .source__margin-word")), "1 en attente");
  assert.equal(find("[data-test=source-tally]"), null);
  assert.equal(find("[data-test=margin-bar-pos]"), null);
  assert.equal(find("[data-test=margin-bar-prev]"), null);
  assert.equal(find("[data-test=margin-bar-next]"), null);
});
