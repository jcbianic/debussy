import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Presets from "./Presets.vue";

const PRESETS = [{ id: "cadrage", label: "Cadrage" }, { id: "construction", label: "Construction" }];
const props = (more = {}) => ({ presets: PRESETS, current: "", modified: false, busy: false, ...more });
const button = (find: (s: string) => Element | null, id: string) => find(`[data-test=board-preset-${id}]`) as HTMLButtonElement;

test("a button per preset, in the board's order, none pressed while none was applied", async () => {
  const { findAll, find } = await mount(Presets, props());
  assert.deepEqual(findAll("[data-test^=board-preset-]").map((b) => b.textContent?.trim()), ["Cadrage", "Construction"]);
  assert.equal(button(find, "cadrage").getAttribute("aria-pressed"), "false");
  assert.equal(find("[data-test=board-presets-modified]"), null);
});

test("a button asks for its preset", async () => {
  const { find, emitted } = await mount(Presets, props());
  button(find, "construction").click();
  assert.deepEqual(emitted.apply, [["construction"]]);
});

test("the last one applied is pressed, and said modified only when the view says so", async () => {
  const { find, set } = await mount(Presets, props({ current: "cadrage" }));
  assert.equal(button(find, "cadrage").getAttribute("aria-pressed"), "true");
  assert.equal(button(find, "construction").getAttribute("aria-pressed"), "false");
  assert.equal(find("[data-test=board-presets-modified]"), null);
  await set({ modified: true });
  assert.equal(find("[data-test=board-presets-modified]")!.textContent, "modifié");
});

test("a board that declares none draws nothing, and while one is applied no button answers", async () => {
  const none = await mount(Presets, props({ presets: [] }));
  assert.equal(none.find("[data-test=board-presets]"), null);
  const busy = await mount(Presets, props({ busy: true }));
  assert.equal(button(busy.find, "cadrage").disabled, true);
});
