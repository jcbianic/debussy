import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import SettingsPace from "./SettingsPace.vue";

const text = (el: Element) => el.textContent!.replace(/\s+/g, " ").trim();
const board = (more = {}) => ({ id: "b", capacity: 3, paused: false, preset: "calm", modified: false, presets: [{ id: "calm", label: "Calme" }, { id: "rush", label: "Coup de feu" }], ...more });
const PLACES = { "presets[0]": 78, "presets[0].id": 79, "presets[0].label": 80, "presets[1]": 90, "presets[1].id": 91, "presets[1].label": 92 };
const mounted = (props = {}) => mount(SettingsPace, { board: board(), places: PLACES, linked: true, ...props });
const row = (find: (s: string) => Element | null, name: string) => find(`[data-test=board-pace-${name}]`)!;

test("the capacity, the pause and the preset applied are the view's, each from this machine, each leading to the board's page", async () => {
  const { find } = await mounted();
  for (const name of ["capacity", "paused", "preset"]) {
    assert.match(text(row(find, name)), /cette machine/, name);
    assert.equal(row(find, name).querySelector("a")!.getAttribute("href"), "/boards/b", name);
  }
  assert.match(text(row(find, "capacity")), /3/);
  assert.match(text(row(find, "paused")), /pas en pause/);
  assert.match(text(row(find, "preset")), /Calme/);
});

test("the values follow the view, not constants of the console", async () => {
  const { find, set } = await mounted();
  await set({ board: board({ capacity: 0, paused: true, preset: "rush", modified: true }) });
  assert.match(text(row(find, "capacity")), /sans limite/);
  assert.match(text(row(find, "paused")), /en pause/);
  assert.match(text(row(find, "preset")), /Coup de feu/);
  assert.match(text(row(find, "preset")), /modifié depuis/);
});

test("without a preset applied, the board says none, and does not say modified", async () => {
  const { find } = await mounted({ board: board({ preset: "", modified: true }) });
  assert.match(text(row(find, "preset")), /aucun/);
  assert.doesNotMatch(text(row(find, "preset")), /modifié/);
});

test("each preset of the file is listed by its id and its label, on its line", async () => {
  const { find, findAll, emitted } = await mounted();
  const items = findAll("[data-test=board-pace-preset-item]");
  assert.equal(items.length, 2);
  assert.match(text(items[1]!.querySelector("[data-key='presets.id']")!), /rush/);
  assert.match(text(items[1]!.querySelector("[data-key='presets.label']")!), /Coup de feu/);
  (items[1]!.querySelector("[data-key='presets.id'] [data-test=board-setting-reveal]") as HTMLElement).click();
  assert.deepEqual(emitted.reveal, [[91]]);
  assert.equal(find("[data-test=board-pace-presets-none]"), null);
});

test("without a preset, the section says the pace is set by hand on the board's page", async () => {
  const { find } = await mounted({ board: board({ presets: [], preset: "" }), places: {} });
  assert.match(text(find("[data-test=board-pace-presets-none]")!), /Aucun preset/);
});
