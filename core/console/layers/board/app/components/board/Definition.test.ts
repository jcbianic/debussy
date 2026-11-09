import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { BoardFile } from "../../utils/boards.ts";
import Definition from "./Definition.vue";

const file = (status: BoardFile["status"], problem = ""): BoardFile => ({ path: "/i/boards/b.toml", status, problem, text: "[board]" });
const props = (more = {}) => ({ file: file("same"), busy: false, failure: "", dirty: false, modelValue: "[board]", ...more });

test("a file that does not read says why, unless it is the active definition, whose problem the page says", async () => {
  const { find, set } = await mount(Definition, props({ file: file("invalid", "board.name : un texte non vide est attendu") }));
  assert.equal(find("[data-test=board-file-problem]")!.textContent!.trim(), "board.name : un texte non vide est attendu");
  await set({ file: file("same", "decisions : se déclare dans un type de carte") });
  assert.equal(find("[data-test=board-file-problem]"), null);
  assert.match(find(".board-definition__file")!.textContent!, /ne se lit plus/);
});

test("the draft is saved once edited", async () => {
  const { find, set, emitted } = await mount(Definition, props());
  assert.equal((find("[data-test=board-save]") as HTMLButtonElement).disabled, true);
  await set({ dirty: true });
  find("[data-test=board-editor]")!.closest("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.deepEqual(emitted.save, [[]]);
});
