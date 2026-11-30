import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { BoardFamily } from "../../utils/boardSettings.ts";
import SettingsSplit from "./SettingsSplit.vue";

const family = (count: number): BoardFamily => ({ id: "split", tables: ["[split]"], status: count ? "set" : "default", count, line: count ? 50 : 0, entries: [], alerts: [], figure: { value: "—" }, facts: [] });
const board = (split_parent: string, types = [{ id: "feature", label: "Fonctionnalité" }]) => ({ split_parent, types });

test("a board with no [split] says a split card keeps its type, and shows the file's grammar for giving one", async () => {
  const { find } = await mount(SettingsSplit, { family: family(0), board: board(""), places: {}, linked: true });
  assert.match(find("[data-test=board-settings-none]")!.textContent!, /non déclaré/i);
  assert.match(find("[data-test=board-split-example]")!.textContent!, /\[split\]\s+parent = "feature"/);
});

test("a board with a [split] says the type a split gives, by its label, on its line", async () => {
  const { find, emitted } = await mount(SettingsSplit, { family: family(1), board: board("feature"), places: { split: 50, "split.parent": 51 }, linked: true });
  assert.match(find("[data-key='split.parent']")!.closest("[data-test=board-setting]")!.textContent!, /Fonctionnalité/);
  (find("[data-test=board-setting-reveal]") as HTMLElement).click();
  assert.deepEqual(emitted.reveal, [[51]]);
  assert.equal(find("[data-test=board-split-example]"), null);
});
