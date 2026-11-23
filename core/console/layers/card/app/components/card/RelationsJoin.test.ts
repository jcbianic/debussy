import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { mount } from "../../../../../test/mount.ts";
import RelationsJoin from "./RelationsJoin.vue";

// The Session layer's own scroll helper, which the conversation draws with: stood in for here (its own tests are the Session layer's).
(globalThis as Record<string, unknown>).useStickyScroll = () => ({ atBottom: ref(true), measure() {}, toBottom() {}, follow() {}, leave() {} });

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

test("Escape closes the panel and goes no further, unless a field already took it", async () => {
  const { find, emitted } = await mount(RelationsJoin, props());
  let reached = 0;
  document.body.addEventListener("keydown", () => { reached += 1; });
  find("textarea")!.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true, cancelable: true }));
  assert.equal(emitted.close!.length, 1);
  assert.equal(reached, 0);
  const taken = new KeyboardEvent("keydown", { key: "Escape", bubbles: true, cancelable: true });
  taken.preventDefault();
  find("textarea")!.dispatchEvent(taken);
  assert.equal(emitted.close!.length, 1);
});

test("the composer takes the focus on opening, but not on a touch screen", async () => {
  const { find } = await mount(RelationsJoin, props());
  assert.equal(document.activeElement, find("textarea"));
  (document.activeElement as HTMLElement).blur();
  const was = globalThis.matchMedia;
  globalThis.matchMedia = ((q: string) => ({ matches: q.includes("coarse") })) as never;
  try {
    const touch = await mount(RelationsJoin, props());
    assert.notEqual(document.activeElement, touch.find("textarea"));
  } finally { globalThis.matchMedia = was; }
});

test("it says now only in a replay", async () => {
  assert.equal((await mount(RelationsJoin, props())).find("[data-test=join-now]"), null);
  assert.ok((await mount(RelationsJoin, props({ replay: true }))).find("[data-test=join-now]"));
});
