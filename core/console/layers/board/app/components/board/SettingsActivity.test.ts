import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import SettingsActivity from "./SettingsActivity.vue";

const text = (el: Element) => el.textContent!.replace(/\s+/g, " ").trim();
const mounted = (props = {}) => mount(SettingsActivity, { board: { activity: { first: "failed", late: 20 } }, places: { activity: 44, "activity.late": 45 }, linked: true, ...props });

test("`first` and `late` are the view's values; `late` has its line, `first` is the default since the file does not write it", async () => {
  const { find, emitted } = await mounted();
  assert.match(text(find("[data-key='activity.late']")!), /20 min/);
  assert.match(text(find("[data-key='activity.first']")!), /par défaut/);
  (find("[data-key='activity.late'] [data-test=board-setting-reveal]") as HTMLElement).click();
  assert.deepEqual(emitted.reveal, [[45]]);
});

test("a `late` of 0 says that no card is ever late; the value follows the view", async () => {
  const { find, set } = await mounted({ board: { activity: { first: "awaits", late: 0 } } });
  assert.match(text(find("[data-key='activity.late']")!), /jamais/);
  await set({ board: { activity: { first: "awaits", late: 90 } } });
  assert.match(text(find("[data-key='activity.late']")!), /90 min/);
});
