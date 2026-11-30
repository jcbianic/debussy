import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { BoardFamily } from "../../utils/boardSettings.ts";
import SettingsFold from "./SettingsFold.vue";

const family = (more: Partial<BoardFamily> = {}): BoardFamily => ({ id: "states", tables: ["[[states]]"], status: "set", count: 4, line: 3, entries: [], alerts: [], figure: { value: 7, unit: { key: "board.settings.figure.states", n: 7 } }, facts: [], ...more });
const body = { default: () => "le détail" };

test("a section is folded by default, and its body, though folded, is in the page for ⌘F to find: hidden until found", async () => {
  const { find } = await mount(SettingsFold, { family: family() }, body);
  assert.equal(find(".board-fold__head")!.getAttribute("aria-expanded"), "false");
  assert.equal(find(".board-fold__body")!.getAttribute("hidden"), "until-found");
  assert.match(find(".board-fold__body")!.textContent!, /le détail/);
});

test("an open section shows its body, and its head folds it again", async () => {
  const { find, emitted } = await mount(SettingsFold, { family: family(), open: true }, body);
  assert.equal(find(".board-fold__head")!.getAttribute("aria-expanded"), "true");
  assert.equal(find(".board-fold__body")!.hasAttribute("hidden"), false);
  (find(".board-fold__head") as HTMLButtonElement).click();
  assert.deepEqual(emitted["update:open"], [[false]]);
});

test("a search that finds its text in the folded body opens the section", async () => {
  const { find, emitted } = await mount(SettingsFold, { family: family() }, body);
  find(".board-fold__body")!.dispatchEvent(new Event("beforematch"));
  assert.deepEqual(emitted["update:open"], [[true]]);
});

test("the head says the family, its figure, its status in words and the table of the grammar it reads; the section wears its status", async () => {
  const { find } = await mount(SettingsFold, { family: family({ status: "warn" }) }, body);
  const head = find(".board-fold__head")!.textContent!;
  assert.match(head, /États/);
  assert.match(head, /7/);
  assert.match(head, /à surveiller/);
  assert.match(head, /\[\[states\]\]/);
  assert.equal(find("[data-test=board-settings-states]")!.getAttribute("data-status"), "warn");
});

test("a family that says nothing has no figure in its head, and a family of the file's several tables says them all", async () => {
  const { find } = await mount(SettingsFold, { family: family({ id: "types", status: "default", tables: ["[[types]]", "[[types.artifacts]]"], figure: { value: "—" } }) }, body);
  assert.equal(find("[data-test=board-fold-figure]"), null);
  assert.match(find(".board-fold__key")!.textContent!, /\[\[types\]\]/);
});
