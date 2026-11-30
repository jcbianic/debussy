import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { BoardFamily } from "../../utils/boardSettings.ts";
import SettingsTile from "./SettingsTile.vue";

const family = (more: Partial<BoardFamily> = {}): BoardFamily => ({ id: "watch", tables: ["[watch]"], status: "set", count: 1, line: 3, entries: [], alerts: [], ...more });

test("the pastille says the status in full, and the tile its family and its count", async () => {
  const { find } = await mount(SettingsTile, { family: family({ status: "warn", count: 2 }) });
  const tile = find("[data-test=board-tile-watch]")!;
  assert.equal(tile.getAttribute("data-status"), "warn");
  assert.equal(find("[data-test=board-tile-status]")!.getAttribute("aria-label"), "à surveiller");
  assert.equal(tile.getAttribute("aria-label"), "Veille : à surveiller, 2");
  assert.match(tile.textContent!, /Veille/);
});

test("the tile leads to the section of its family, and says which when it is chosen", async () => {
  const { find, emitted } = await mount(SettingsTile, { family: family() });
  assert.equal(find("[data-test=board-tile-watch]")!.getAttribute("href"), "#board-settings-watch");
  (find("[data-test=board-tile-watch]") as HTMLElement).click();
  assert.deepEqual(emitted.goto, [["watch"]]);
});

test("a family whose file was not checked wears no pastille, and the tile says so", async () => {
  const { find } = await mount(SettingsTile, { family: family({ status: "unchecked", count: 3 }) });
  assert.equal(find("[data-test=board-tile-status]"), null);
  assert.equal(find("[data-test=board-tile-watch]")!.getAttribute("data-status"), "unchecked");
  assert.equal(find("[data-test=board-tile-watch]")!.getAttribute("aria-label"), "Veille : non vérifié, 3");
});
