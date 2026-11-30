import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import SettingsLegend from "./SettingsLegend.vue";

test("the legend names the statuses the page's tiles wear, each once, in the same order whatever the families'", async () => {
  const { findAll } = await mount(SettingsLegend, { statuses: ["warn", "set", "set", "default", "warn"] });
  assert.deepEqual(findAll("[data-test=board-legend-item]").map((i) => [i.getAttribute("data-status"), i.textContent!.trim()]), [["set", "réglé"], ["default", "par défaut"], ["warn", "à surveiller"]]);
});

test("a page with no family has no legend", async () => {
  const { find } = await mount(SettingsLegend, { statuses: [] });
  assert.equal(find("[data-test=board-legend]"), null);
});
