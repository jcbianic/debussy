import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import RelationsJoin from "./RelationsJoin.vue";

const chat = { runs: [], queue: [] };
const props = (more = {}) => ({ name: "d1", session: "s2", chat, now: Date.parse("2026-11-19T10:30:00Z"), live: false, busy: false, failure: "", message: "", files: [], ...more });

test("the panel says whose conversation it is, links to its session's page, draws the conversation and its composer", async () => {
  const { find } = await mount(RelationsJoin, props());
  assert.equal(find("[data-test=join-name]")!.textContent, "d1");
  assert.equal(find("[data-test=join-page]")!.getAttribute("href"), "/observability/sessions/s2");
  assert.ok(find("[data-test=message]"), "the composer");
  assert.equal(find("[data-test=join-archived]"), null);
  assert.equal(find("[data-test=join-reading]"), null);
});

test("an archived session says that a message wakes it; a run under way changes the composer's help; with no chat it says it is read", async () => {
  assert.ok((await mount(RelationsJoin, props({ archived: true }))).find("[data-test=join-archived]"));
  const idle = (await mount(RelationsJoin, props())).find("textarea")!.getAttribute("placeholder");
  const live = (await mount(RelationsJoin, props({ live: true }))).find("textarea")!.getAttribute("placeholder");
  assert.notEqual(idle, live);
  assert.ok((await mount(RelationsJoin, props({ chat: null }))).find("[data-test=join-reading]"));
});

test("× asks to close and a send asks to tell", async () => {
  const { find, emitted } = await mount(RelationsJoin, props({ message: "salut" }));
  find("[data-test=join-close]")!.dispatchEvent(new Event("click", { bubbles: true }));
  assert.equal(emitted.close!.length, 1);
  find("textarea")!.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", ctrlKey: true, bubbles: true }));
  assert.equal(emitted.tell?.length, 1);
});
