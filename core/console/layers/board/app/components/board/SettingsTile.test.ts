import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { BoardFamily } from "../../utils/boardSettings.ts";
import SettingsTile from "./SettingsTile.vue";

const family = (more: Partial<BoardFamily> = {}): BoardFamily => ({ id: "watch", tables: ["[watch]"], status: "set", count: 1, line: 3, entries: [], alerts: [], figure: { value: "30m", unit: { key: "board.settings.figure.alert" } }, facts: [], ...more });

test("the pastille says the status in full, and the tile its family and its figure", async () => {
  const { find } = await mount(SettingsTile, { family: family({ status: "warn", count: 2 }) });
  const tile = find("[data-test=board-tile-watch]")!;
  assert.equal(tile.getAttribute("data-status"), "warn");
  assert.equal(find("[data-test=board-tile-status]")!.getAttribute("aria-label"), "à surveiller");
  assert.equal(tile.getAttribute("aria-label"), "Veille : 30m avant alerte, à surveiller");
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
  assert.equal(find("[data-test=board-tile-watch]")!.getAttribute("aria-label"), "Veille : 30m avant alerte, non vérifié");
});

test("a tile reads in three lines: the family and its status, its figure with its unit, its facts", async () => {
  const { find } = await mount(SettingsTile, { family: family({ id: "states", status: "set", figure: { value: 7, unit: { key: "board.settings.figure.states", n: 7 } }, facts: [{ key: "board.settings.facts.start", n: 1 }, { key: "board.settings.facts.ends", n: 2 }] }) });
  assert.equal(find("[data-test=board-tile-figure]")!.textContent!.trim(), "7 états");
  assert.equal(find("[data-test=board-tile-facts]")!.textContent!.trim(), "1 départ · 2 fins");
  assert.equal(find("[data-test=board-tile-states] .board-tile__label")!.textContent, "États");
});

test("a figure with no unit is said alone, and a tile with no fact has no line of facts", async () => {
  const { find } = await mount(SettingsTile, { family: family({ status: "default", figure: { value: "—" }, facts: [] }) });
  assert.equal(find("[data-test=board-tile-figure]")!.textContent!.trim(), "—");
  assert.equal(find("[data-test=board-tile-facts]"), null);
});

test("the figure is said in the tile's label, so that the tile is read whole by a screen reader", async () => {
  const { find } = await mount(SettingsTile, { family: family({ figure: { value: 60, unit: { key: "board.settings.figure.late" } } }) });
  assert.equal(find("[data-test=board-tile-watch]")!.getAttribute("aria-label"), "Veille : 60 min avant retard, réglé");
});
