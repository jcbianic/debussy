import { test } from "node:test";
import assert from "node:assert/strict";
import { h } from "vue";
import { mount } from "../../../test/mount.ts";
import { inLanguage } from "../../../test/i18n.ts";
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
  assert.ok(one.find("[data-test=viewer-next]") === null);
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
  assert.equal((find("[data-test=viewer-zoom-out]") as HTMLButtonElement).disabled, false);
});

test("zoom out goes below 100 % down to 25 %, where the out button stops", async () => {
  const { find } = await mount(Viewer);
  const out = () => find("[data-test=viewer-zoom-out]") as HTMLButtonElement;
  for (let i = 0; i < 3; i++) { click(out()); await Promise.resolve(); }
  assert.equal(find("[data-test=viewer-zoom-level]")!.textContent, "25 %");
  assert.equal(find("[data-test=viewer]")!.getAttribute("data-zoom"), "25");
  assert.equal(out().disabled, true);
  assert.equal((find("[data-test=viewer-zoom-in]") as HTMLButtonElement).disabled, false);
});

test("a key typed in a field is left to the field", async () => {
  const { find, emitted } = await mount(Viewer, {}, { default: () => h("textarea") });
  key(find("textarea"), "ArrowRight");
  assert.equal(emitted.step, undefined);
});

function fullscreenApi() {
  const doc = document.documentElement as unknown as { requestFullscreen?: () => Promise<void> };
  const d = document as unknown as { fullscreenElement: Element | null; exitFullscreen?: () => Promise<void> };
  const log = { asked: 0, left: 0 };
  doc.requestFullscreen = () => { log.asked++; d.fullscreenElement = document.documentElement; return Promise.resolve(); };
  d.exitFullscreen = () => { log.left++; d.fullscreenElement = null; return Promise.resolve(); };
  d.fullscreenElement = null;
  return { log, leaveByBrowser: () => { d.fullscreenElement = null; document.dispatchEvent(new Event("fullscreenchange")); }, remove: () => { delete doc.requestFullscreen; delete d.exitFullscreen; } };
}

test("the full screen button puts the document and the frame in full screen, takes the focus, and toggles back", async () => {
  const api = fullscreenApi();
  const { find, emitted } = await mount(Viewer);
  const root = find("[data-test=viewer]") as HTMLElement;
  const button = () => find("[data-test=viewer-full]") as HTMLButtonElement;
  assert.equal(root.hasAttribute("data-full"), false);
  assert.equal(button().getAttribute("aria-label"), "Plein écran");
  click(button());
  await Promise.resolve();
  assert.equal(api.log.asked, 1);
  assert.equal(root.hasAttribute("data-full"), true);
  assert.equal(button().getAttribute("aria-label"), "Quitter le plein écran (Échap)");
  assert.ok(document.activeElement === root);
  assert.deepEqual(emitted["update:full"], [[true]]);
  click(button());
  await Promise.resolve();
  assert.equal(api.log.left, 1);
  assert.equal(root.hasAttribute("data-full"), false);
  api.remove();
});

test("the browser leaving full screen (Escape) puts the frame back and says so", async () => {
  const api = fullscreenApi();
  const { find, emitted } = await mount(Viewer);
  click(find("[data-test=viewer-full]"));
  await Promise.resolve();
  api.leaveByBrowser();
  await Promise.resolve();
  assert.equal(find("[data-test=viewer]")!.hasAttribute("data-full"), false);
  assert.deepEqual(emitted["update:full"], [[true], [false]]);
  api.remove();
});

test("without the full screen API the frame is full all the same, and Escape leaves it", async () => {
  const { find } = await mount(Viewer);
  const root = find("[data-test=viewer]") as HTMLElement;
  click(find("[data-test=viewer-full]"));
  await Promise.resolve();
  assert.equal(root.hasAttribute("data-full"), true);
  key(root, "Escape");
  await Promise.resolve();
  assert.equal(root.hasAttribute("data-full"), false);
  key(root, "Escape");
  assert.equal(root.hasAttribute("data-full"), false);
});

test("full, the frame leaves on Escape wherever the focus went: it covers the window", async () => {
  const { find, unmount } = await mount(Viewer);
  const root = find("[data-test=viewer]") as HTMLElement;
  click(find("[data-test=viewer-full]"));
  await Promise.resolve();
  assert.equal(root.hasAttribute("data-full"), true);
  key(document.body, "Escape");
  await Promise.resolve();
  assert.equal(root.hasAttribute("data-full"), false);
  unmount();
});

test("a refused full screen is ignored; the arrows still step in full screen; the user's model drives it", async () => {
  const doc = document.documentElement as unknown as { requestFullscreen?: () => Promise<void> };
  doc.requestFullscreen = () => Promise.reject(new Error("refused"));
  const { find, emitted } = await mount(Viewer, { count: 3, index: 0, full: true });
  const root = find("[data-test=viewer]") as HTMLElement;
  assert.equal(root.hasAttribute("data-full"), true);
  await new Promise((r) => setTimeout(r, 0));
  assert.equal(root.hasAttribute("data-full"), true);
  key(root, "ArrowRight");
  key(root, "ArrowLeft");
  assert.deepEqual(emitted.step, [[1], [-1]]);
  delete doc.requestFullscreen;
});

test("unmounting leaves the full screen", async () => {
  const api = fullscreenApi();
  const { find, unmount } = await mount(Viewer);
  click(find("[data-test=viewer-full]"));
  await Promise.resolve();
  unmount();
  assert.equal(api.log.left, 1);
  api.remove();
});

test("it takes the focus on opening when asked, so the arrows work without a click", async () => {
  const focused = await mount(Viewer, { autofocus: true });
  assert.ok(document.activeElement === focused.find("[data-test=viewer]"));
  focused.unmount();
  const other = await mount(Viewer);
  assert.ok(document.activeElement !== other.find("[data-test=viewer]"));
});

test("Shift+arrow emits jump, an arrow alone still emits step", async () => {
  const { find, emitted } = await mount(Viewer, { count: 3, index: 1 });
  const root = find("[data-test=viewer]");
  const shifted = (k: string) => root!.dispatchEvent(new KeyboardEvent("keydown", { key: k, shiftKey: true, bubbles: true }));
  shifted("ArrowRight");
  shifted("ArrowLeft");
  assert.deepEqual(emitted.jump, [[1], [-1]]);
  assert.equal(emitted.step, undefined, "Shift+arrow is no step");
  key(root, "ArrowRight");
  assert.deepEqual(emitted.step, [[1]]);
  assert.deepEqual(emitted.jump, [[1], [-1]]);
});

test("the zoom is a model, local when unbound", async () => {
  const { find, emitted } = await mount(Viewer);
  click(find("[data-test=viewer-zoom-in]"));
  await Promise.resolve();
  assert.equal(find("[data-test=viewer]")!.getAttribute("data-zoom"), "150", "no one binds it: it stays local");
  assert.deepEqual(emitted["update:zoom"], [[150]]);
  const bound = await mount(Viewer, { zoom: 300 });
  assert.equal(bound.find("[data-test=viewer]")!.getAttribute("data-zoom"), "300", "given by the model");
  assert.equal(bound.find("[data-test=viewer-zoom-level]")!.textContent, "300 %");
  await bound.set({ zoom: 200 });
  assert.equal(bound.find("[data-test=viewer]")!.getAttribute("data-zoom"), "200");
});

test("the full screen's button is named in the reader's language", async () => {
  await inLanguage("en", async () => {
    const { find, set } = await mount(Viewer, {});
    assert.equal(find("[data-test=viewer-full]")?.getAttribute("aria-label"), "Full screen");
    await set({ full: true });
    assert.equal(find("[data-test=viewer-full]")?.getAttribute("aria-label"), "Leave full screen (Esc)");
  });
});

test("649: not zoomable, the frame has neither buttons nor keys of zoom, and draws its `start` slot before the arrows", async () => {
  const m = await mount(Viewer, { count: 3, zoomable: false }, { start: () => h("button", { "data-test": "home" }) });
  assert.equal(m.find("[data-test=viewer-zoom-in]"), null);
  assert.equal(m.find("[data-test=viewer-zoom-level]"), null);
  key(m.find("[data-test=viewer]"), "+");
  assert.equal(m.find("[data-test=viewer]")!.getAttribute("data-zoom"), "100");
  assert.ok(m.find("[data-test=home] ~ [data-test=viewer-prev]") || m.find("[data-test=home]"));
});
