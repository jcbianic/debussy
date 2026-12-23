import { test } from "node:test";
import assert from "node:assert/strict";
import { h } from "vue";
import { mount } from "../../../../../test/mount.ts";
import TextUnit from "./TextUnit.vue";

const tick = () => new Promise((r) => setTimeout(r, 0));

test("a unit's gutter says its lines, and its « + » says what it comments", async () => {
  const one = await mount(TextUnit, { unit: { from: 3, to: 3 }, margin: true }, { default: () => h("code", "x") });
  assert.equal(one.find("[data-test=source-n]")!.textContent!.trim(), "3");
  assert.equal(one.find("[data-test=source-add]")!.getAttribute("aria-label"), "Commenter la ligne 3");
  assert.equal(one.find("#L3")!.getAttribute("data-to"), "3");
  one.unmount();
  const block = await mount(TextUnit, { unit: { from: 3, to: 4 }, margin: true, on: { range: true, noted: true } }, { default: () => h("p", "Un para") });
  assert.equal(block.find("[data-test=source-n]")!.textContent!.trim(), "3–4");
  assert.equal(block.find("[data-test=source-add]")!.getAttribute("aria-label"), "Commenter les lignes 3 à 4");
  assert.equal(block.find("[data-test=source-row] [role=cell] p")!.textContent, "Un para");
  assert.ok(block.find("[data-range][data-noted]"));
  assert.equal(block.find(".source__inset"), null, "nothing inserted without notes");
  block.unmount();
});

test("the number marks, the « + » asks, and a press on either may begin a drag; with no margin, the number is only read", async () => {
  const { find, emitted, unmount } = await mount(TextUnit, { unit: { from: 1, to: 1 }, margin: true }, { default: () => h("code", "x"), notes: () => h("i", "fil") });
  find("[data-test=source-n]")!.dispatchEvent(new MouseEvent("pointerdown", { bubbles: true }));
  find("[data-test=source-add]")!.dispatchEvent(new MouseEvent("pointerdown", { bubbles: true }));
  (find("[data-test=source-n]") as HTMLElement).click();
  (find("[data-test=source-add]") as HTMLElement).click();
  await tick();
  assert.deepEqual(emitted.press?.map((e) => e[1]), [false, true]);
  assert.equal(emitted.mark?.length, 1);
  assert.equal(emitted.ask?.length, 1, "a click on the « + » is not a click on the number");
  assert.equal(find(".source__inset")!.textContent, "fil");
  unmount();
  const bare = await mount(TextUnit, { unit: { from: 1, to: 1 }, margin: false }, { default: () => h("code", "x") });
  assert.equal(bare.find("[data-test=source-add]"), null);
  assert.equal(bare.find("[data-test=source-n]"), null);
  assert.equal(bare.find("[role=cell]")!.textContent!.trim(), "1");
  bare.unmount();
});

test("without its numbers a unit keeps its anchor, its span, its tints and its notes, and draws no gutter", async () => {
  const { find, unmount } = await mount(TextUnit, { unit: { from: 3, to: 4 }, margin: true, numbered: false, on: { range: true, noted: true } }, { default: () => h("p", "Un para"), notes: () => h("i", "fil") });
  assert.equal(find("[data-test=source-n]"), null);
  assert.equal(find("[data-test=source-add]"), null);
  assert.equal(find(".source__n"), null);
  const row = find("#L3")!;
  assert.equal(row.getAttribute("data-from"), "3");
  assert.equal(row.getAttribute("data-to"), "4");
  assert.ok(find("[data-range][data-noted]"));
  assert.equal(find(".source__inset")!.textContent, "fil");
  unmount();
});

test("488:C2 a numbered unit draws no Supprimer in its cell, whatever `strikes` says, and a bullet's group keeps its ⌫", async () => {
  const line = await mount(TextUnit, { unit: { from: 3, to: 3 }, margin: true, strikes: "can" }, { default: () => h("code", "x") });
  assert.equal(line.find("[data-test=source-strike]"), null);
  line.unmount();
  const item = await mount(TextUnit, { unit: { from: 3, to: 3 }, margin: true, numbered: false, item: true, strikes: "set" }, { default: () => h("p", "x") });
  assert.equal(item.find(".source__judge [data-test=source-strike]")!.getAttribute("aria-pressed"), "true");
  item.unmount();
});

test("488:C5 the tag of a waiting passage sits in the line's cell, right after its content", async () => {
  const waiting = { lit: false, tags: [{ index: 0, n: 1, kind: "comment" }] };
  const { find } = await mount(TextUnit, { unit: { from: 3, to: 3 }, margin: true, waiting }, { default: () => h("code", "x") });
  const tag = find(".source__cell > [data-test=source-tag]")!;
  assert.ok(tag);
  assert.equal(tag.previousElementSibling!.tagName, "CODE");
});

test("543:C3 `pulse` rings the row once, though no element waits", async () => {
  const { find } = await mount(TextUnit, { unit: { from: 3, to: 3 }, margin: true, on: { pulse: true } }, { default: () => h("code", "x") });
  assert.equal(find("[data-test=source-row]")!.getAttribute("data-pulse"), "true");
});

test("a bullet takes the focus of a finger, which hovers nothing: its gestures show; a passage without them takes none", async () => {
  const at = async (props: { margin: boolean; item?: boolean }) => (await mount(TextUnit, { unit: { from: 3, to: 3 }, numbered: false, ...props }, { default: () => h("p", "x") })).find("[data-test=source-row]")!.getAttribute("tabindex");
  assert.deepEqual([await at({ margin: true, item: true }), await at({ margin: true }), await at({ margin: false, item: true })], ["-1", null, null]);
});
