import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import SettingsLine from "./SettingsLine.vue";

test("a line is a short chip « L4 » that reveals the line in the editor while it shows this file", async () => {
  const { find, emitted } = await mount(SettingsLine, { line: 4, linked: true });
  const chip = find("[data-test=board-setting-reveal]") as HTMLElement;
  assert.equal(chip.textContent!.trim(), "L4");
  assert.equal(chip.getAttribute("title"), "Voir dans le fichier, ligne 4");
  chip.click();
  assert.deepEqual(emitted.reveal, [[4]]);
});

test("while the editor shows another file, the line is said and leads nowhere", async () => {
  const { find } = await mount(SettingsLine, { line: 4, linked: false });
  assert.equal(find("[data-test=board-setting-reveal]"), null);
  assert.equal(find(".board-reveal")!.textContent!.trim(), "L4");
});

test("a place the file does not declare has no chip", async () => {
  const { find } = await mount(SettingsLine, { line: 0, linked: true });
  assert.equal(find(".board-reveal"), null);
});
