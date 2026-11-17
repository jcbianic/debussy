import { test } from "node:test";
import assert from "node:assert/strict";
import { nextTick } from "vue";
import { mount } from "../../../test/mount.ts";
import Moves from "./Moves.vue";

const moves = [{ state: "doing", label: "En cours", refused: "" }, { state: "done", label: "Fait", refused: "pas depuis todo" }];

test("the moves are a menu of the board's other states, one it refuses greyed out with its reason", async () => {
  const { findAll } = await mount(Moves, { moves, busy: false });
  const options = findAll("option") as HTMLOptionElement[];
  assert.deepEqual(options.map((o) => o.textContent), ["déplacer vers…", "En cours", "Fait — pas depuis todo"]);
  assert.deepEqual(options.map((o) => o.disabled), [false, false, true]);
});

test("the button asks for the state chosen, and only for a chosen one; the menu is empty again", async () => {
  const { find, emitted } = await mount(Moves, { moves, busy: false });
  const menu = find("select") as HTMLSelectElement;
  const button = find("[data-test=moves-submit]") as HTMLButtonElement;
  assert.equal(button.disabled, true);
  menu.value = "doing";
  menu.dispatchEvent(new Event("change"));
  await nextTick();
  assert.equal(button.disabled, false);
  button.click();
  await nextTick();
  assert.deepEqual(emitted.move, [["doing"]]);
  assert.equal(menu.value, "");
});

test("the attributes go to the menu, so that a page can name it", async () => {
  const { find } = await mount(Moves, { moves, busy: false, "data-test": "card-move" });
  assert.equal(find("select")!.getAttribute("data-test"), "card-move");
  assert.equal(find("form")!.getAttribute("data-test"), null);
});
