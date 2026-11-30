import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import SettingsWatch from "./SettingsWatch.vue";

const text = (el: Element) => el.textContent!.replace(/\s+/g, " ").trim();
const watch = (more = {}) => ({ steward: { function: "task-steward", agent: "watcher", agent_name: "WATCHER" }, pool: 5, stalled: 30, tries: 2, ...more });
const mounted = (props = {}) => mount(SettingsWatch, { board: { watch: watch() }, places: { watch: 47, "watch.pool": 48 }, linked: true, ...props });

test("each key says the view's value; `pool` is written on its line, the others are by default", async () => {
  const { find, emitted } = await mounted({ board: { watch: watch({ pool: 8 }) } });
  assert.match(text(find("[data-key='watch.pool']")!), /8/);
  assert.match(text(find("[data-key='watch.stalled']")!), /30 min/);
  assert.match(text(find("[data-key='watch.stalled']")!), /par défaut/);
  assert.match(text(find("[data-key='watch.tries']")!), /par défaut/);
  assert.doesNotMatch(text(find("[data-key='watch.pool']")!), /par défaut/);
  (find("[data-key='watch.pool'] [data-test=board-setting-reveal]") as HTMLElement).click();
  assert.deepEqual(emitted.reveal, [[48]]);
});

test("the post is held by a name, a link to its page", async () => {
  const { find } = await mounted();
  assert.equal(find("[data-key='watch.steward'] a")!.getAttribute("href"), "/agents/watcher");
  assert.match(text(find("[data-key='watch.steward']")!), /WATCHER/);
});

test("the values are the view's, not constants of the console", async () => {
  const { find, set } = await mounted();
  await set({ board: { watch: watch({ tries: 7, stalled: 12 }) } });
  assert.match(text(find("[data-key='watch.tries']")!), /7/);
  assert.match(text(find("[data-key='watch.stalled']")!), /12 min/);
});
