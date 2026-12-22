import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import LaneHead from "./LaneHead.vue";

const lane = (more = {}) => ({ lot: "1.9.0", state: "open", count: 7, owed: 0, folded: false, ...more });
const lot = { name: "1.9.0", goal: "Livrer le board en couloirs", state: "open", cards: 7 };
const text = (el: Element | null) => el?.textContent?.replace(/\s+/g, " ").trim();

test("a lane's head names its lot, its goal in a line (whole in its title) and its count", async () => {
  const { find } = await mount(LaneHead, { lane: lane(), lot });
  assert.equal(text(find("[data-test=lane-name]")), "1.9.0");
  assert.equal(text(find("[data-test=lane-goal]")), "Livrer le board en couloirs");
  assert.equal(find("[data-test=lane-goal]")!.getAttribute("title"), "Livrer le board en couloirs");
  assert.equal(text(find("[data-test=lane-count]")), "7 cartes");
});

test("the lane of no lot is named so, with no goal of a lot", async () => {
  const { find } = await mount(LaneHead, { lane: lane({ lot: "" }) });
  assert.equal(text(find("[data-test=lane-name]")), "Sans lot");
  assert.ok(find("[data-test=lane-goal]"));
});

test("a landed lot says so", async () => {
  const { find } = await mount(LaneHead, { lane: lane({ state: "landed" }), lot: { ...lot, state: "landed" } });
  assert.ok(find("[data-test=lane-landed]"));
  assert.equal((await mount(LaneHead, { lane: lane(), lot })).find("[data-test=lane-landed]"), null);
});

test("597:C6 the cards owed to you are counted in a folded lane only, and the button folds it", async () => {
  const open = await mount(LaneHead, { lane: lane({ owed: 2 }), lot });
  assert.equal(open.find("[data-test=lane-owed]"), null);
  assert.equal(open.find("[data-test=lane-fold]")!.getAttribute("aria-expanded"), "true");
  const { find, emitted } = await mount(LaneHead, { lane: lane({ owed: 2, folded: true }), lot });
  assert.equal(text(find("[data-test=lane-owed]")), "2 à vous");
  assert.equal(find("[data-test=lane-fold]")!.getAttribute("aria-expanded"), "false");
  (find("[data-test=lane-fold]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.fold, [[]]);
});

test("637:C1 a lot's lane has the button of its conversation, the lane of no lot none; its click asks to talk, never to fold", async () => {
  const { find, emitted } = await mount(LaneHead, { lane: lane(), lot, talking: false });
  (find("[data-test=talk-button]") as HTMLButtonElement).click();
  assert.deepEqual([emitted.talk, emitted.fold], [[["1.9.0"]], undefined]);
  assert.equal((await mount(LaneHead, { lane: lane({ lot: "" }), talking: false })).find("[data-test=talk-button]"), null);
});

test("637:C8 the button's name cites the lot, and aria-expanded follows the panel", async () => {
  const { find, set } = await mount(LaneHead, { lane: lane(), lot, talking: false });
  const button = find("[data-test=talk-button]")!;
  assert.equal(button.getAttribute("aria-label"), "Parler au steward du lot 1.9.0");
  assert.equal(button.getAttribute("title"), "Parler au steward du lot 1.9.0");
  assert.equal(button.getAttribute("aria-expanded"), "false");
  assert.ok(button.id);
  await set({ talking: true });
  assert.equal(button.getAttribute("aria-expanded"), "true");
});

test("647:C7 an abandoned lot says « abandonné », never « atterri »", async () => {
  const { find } = await mount(LaneHead, { lane: lane({ state: "abandoned" }), lot: { ...lot, state: "abandoned" } });
  assert.equal(text(find("[data-test=lane-landed]")), "abandonné");
  assert.doesNotMatch(find(".lane-head")!.textContent!, /atterri/);
});
