import { test } from "node:test";
import assert from "node:assert/strict";
import { h } from "vue";
import { mount } from "../../../test/mount.ts";
import Viewer from "./Viewer.vue";

const click = (el: Element | null) => (el as HTMLButtonElement).click();
const key = (el: Element | null, k: string) => el!.dispatchEvent(new KeyboardEvent("keydown", { key: k, bubbles: true }));

test("the arrows and the buttons ask for a step; a single image has no step to take", async () => {
  const many = await mount(Viewer, { count: 3, index: 1 });
  assert.equal(many.find("[data-test=viewer-count]")!.textContent, "2 / 3");
  click(many.find("[data-test=viewer-next]"));
  click(many.find("[data-test=viewer-prev]"));
  key(many.find("[data-test=viewer]"), "ArrowRight");
  key(many.find("[data-test=viewer]"), "ArrowLeft");
  assert.deepEqual(many.emitted.step, [[1], [-1], [1], [-1]]);
  const one = await mount(Viewer, { count: 1 });
  assert.equal(one.find("[data-test=viewer-next]"), null);
});

test("zoom steps in and out with the buttons and the keys, goes back to 100 %, and is given to the stage", async () => {
  const { find } = await mount(Viewer);
  const level = () => find("[data-test=viewer-zoom-level]")!.textContent;
  click(find("[data-test=viewer-zoom-in]"));
  click(find("[data-test=viewer-zoom-in]"));
  await Promise.resolve();
  assert.equal(level(), "200 %");
  assert.equal(find("[data-test=viewer]")!.getAttribute("data-zoom"), "200");
  key(find("[data-test=viewer]"), "-");
  await Promise.resolve();
  assert.equal(level(), "150 %");
  click(find("[data-test=viewer-zoom-level]"));
  await Promise.resolve();
  assert.equal(level(), "100 %");
  assert.equal((find("[data-test=viewer-zoom-out]") as HTMLButtonElement).disabled, true);
});

test("a key typed in a field is left to the field", async () => {
  const { find, emitted } = await mount(Viewer, {}, { default: () => h("textarea") });
  key(find("textarea"), "ArrowRight");
  assert.equal(emitted.step, undefined);
});

test("it goes full screen, from the button or the f key; the browser's own exit is followed", async () => {
  const { find } = await mount(Viewer);
  const root = find("[data-test=viewer]") as HTMLElement;
  let asked = 0;
  root.requestFullscreen = () => { asked++; return Promise.resolve(); };
  click(find("[data-test=viewer-full]"));
  key(root, "f");
  assert.equal(asked, 2);
  Object.defineProperty(document, "fullscreenElement", { value: root, configurable: true });
  document.dispatchEvent(new Event("fullscreenchange"));
  await Promise.resolve();
  assert.equal(root.getAttribute("data-full"), "true");
  assert.equal(find("[data-test=viewer-full]")!.textContent!.trim(), "Quitter le plein écran");
  let left = 0;
  document.exitFullscreen = () => { left++; return Promise.resolve(); };
  click(find("[data-test=viewer-full]"));
  assert.equal(left, 1);
  Object.defineProperty(document, "fullscreenElement", { value: null, configurable: true });
  document.dispatchEvent(new Event("fullscreenchange"));
  await Promise.resolve();
  assert.equal(root.getAttribute("data-full"), null);
});

test("it takes the focus on opening when asked, so the arrows work without a click", async () => {
  const focused = await mount(Viewer, { autofocus: true });
  assert.equal(document.activeElement, focused.find("[data-test=viewer]"));
  focused.unmount();
  const other = await mount(Viewer);
  assert.notEqual(document.activeElement, other.find("[data-test=viewer]"));
});
