import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import TalkPane from "./TalkPane.vue";

const session = { id: "s1", name: "talk-air" };
const talk = (name: string) => ({ name, archived: false, outcome: "", title: `Titre ${name}`, current: null, cost_usd: 0.5, working: false, due: false });
const persona = { id: "air", name: "Air", has_face: false };
const base = { title: "Conversation · Air", chat: null, now: 0, busy: false, failure: "", message: "", files: [] as File[], conversations: [talk("talk-air.2"), talk("talk-air")], selected: "talk-air.2", fresh: false, persona, agentTo: "/agents/air", retitleFailure: "", session };

test("the pane draws the head, the conversations' bar and the composer, with no drawer around them", async () => {
  const { find } = await mount(TalkPane, base);
  assert.equal(find("[data-slideover]"), null);
  assert.ok(find("[data-test=talk-page]"));
  assert.ok(find("[data-test=talks]"));
  assert.ok(find("[data-test=talk-start]"));
  assert.ok(find("[data-test=talk]"));
});

test("it says what the Director does: tell, pick, begin and retitle, and dismiss from the head", async () => {
  const { find, findAll, emitted } = await mount(TalkPane, { ...base, message: "Salut" });
  find("[data-test=talk-start] form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.deepEqual(emitted.tell, [[]]);
  const buttons = findAll("[data-test=talk-pick] button") as HTMLElement[];
  buttons[1]!.click();
  assert.deepEqual(emitted.pick, [["talk-air"]]);
  buttons[2]!.click();
  assert.deepEqual(emitted.begin, [[]]);
  (find("[data-test=title-text]") as HTMLElement).click();
  await new Promise((r) => setTimeout(r, 0));
  const input = find("[data-test=title-input]") as HTMLInputElement;
  input.value = "Mon titre";
  input.dispatchEvent(new Event("input"));
  find(".sess-title__form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.deepEqual(emitted.retitle, [["Mon titre"]]);
  (find("[data-test=talk-head-close]") as HTMLElement).click();
  assert.deepEqual(emitted.dismiss, [[]]);
});
