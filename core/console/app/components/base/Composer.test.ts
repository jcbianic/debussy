import { test, afterEach } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import Composer from "./Composer.vue";

const photo = new File(["x"], "photo.png", { type: "image/png" });
const props = (files?: File[]) => ({ modelValue: "", files });

test("a file waits as a chip, removable, and files alone may be sent", async () => {
  const { find, findAll, emitted } = await mount(Composer, props([photo]));
  assert.match(findAll("[data-test=chip]")[0]?.textContent ?? "", /photo\.png/);
  assert.equal(find("button[type=submit]")?.hasAttribute("disabled"), false, "files alone make a message");
  (find("[data-test=chip-remove]") as HTMLElement).click();
  assert.deepEqual(emitted["update:files"]?.[0], [[]]);
});

test("without text nor file the message cannot be sent", async () => {
  const { find } = await mount(Composer, props([]));
  assert.equal(find("button[type=submit]")?.hasAttribute("disabled"), true);
});

test("a dropped file joins the waiting ones", async () => {
  const { find, emitted } = await mount(Composer, props([]));
  const drop = new Event("drop", { bubbles: true, cancelable: true });
  Object.defineProperty(drop, "dataTransfer", { value: { files: [photo] } });
  find("[data-test=composer]")?.dispatchEvent(drop);
  assert.deepEqual(emitted["update:files"]?.[0], [[photo]]);
});

test("not bound to files, it offers none", async () => {
  const { find } = await mount(Composer, props());
  assert.equal(find("[data-test=attach]"), null);
  assert.equal(find("button[type=submit]")?.hasAttribute("disabled"), true);
});

test("a file above the composer is signalled, and no longer once it leaves", async () => {
  const { find } = await mount(Composer, props([]));
  const form = find("[data-test=composer]")!;
  form.dispatchEvent(new Event("dragover", { bubbles: true, cancelable: true }));
  await new Promise((r) => setTimeout(r));
  assert.equal(form.hasAttribute("data-drop"), true);
  form.dispatchEvent(new Event("dragleave", { bubbles: true }));
  await new Promise((r) => setTimeout(r));
  assert.equal(form.hasAttribute("data-drop"), false);
});

// Keys: one behaviour, in the composer, for every form and conversation that uses it.
const hint = "Entrée envoie · Maj+Entrée : nouvelle ligne";
const win = window as unknown as Record<string, unknown>;
const original = win.matchMedia;
afterEach(() => { win.matchMedia = original; });   // one process runs every file: the stub leaves nothing behind
const pointer = (fine: boolean) => { (window as unknown as Record<string, unknown>).matchMedia = (q: string) => ({ matches: q === "(pointer: fine)" && fine }); };
const press = (el: Element, init: KeyboardEventInit & { keyCode?: number }) => {
  const e = new KeyboardEvent("keydown", { key: "Enter", bubbles: true, cancelable: true, ...init });
  if (init.keyCode) Object.defineProperty(e, "keyCode", { value: init.keyCode });
  el.dispatchEvent(e);
  return e;
};
const typed = async (more: Record<string, unknown> = {}, fine = true) => {
  pointer(fine);
  const m = await mount(Composer, { modelValue: "bonjour", ...more });
  return { ...m, area: m.find("textarea")! };
};

test("Enter sends once and does not break the line; Shift+Enter breaks it and sends nothing", async () => {
  const { area, emitted } = await typed();
  assert.equal(press(area, {}).defaultPrevented, true);
  assert.equal(emitted.submit?.length, 1);
  assert.equal(press(area, { shiftKey: true }).defaultPrevented, false);
  assert.equal(emitted.submit?.length, 1);
});

test("Ctrl+Enter and Cmd+Enter send, even on a touch screen", async () => {
  const { area, emitted } = await typed({}, false);
  press(area, { ctrlKey: true });
  press(area, { metaKey: true });
  assert.equal(emitted.submit?.length, 2);
});

test("a touch screen keeps Enter for the line break", async () => {
  const { area, emitted, find } = await typed({}, false);
  assert.equal(press(area, {}).defaultPrevented, false);
  assert.equal(emitted.submit, undefined);
  assert.equal(find("[data-test=composer-hint]"), null);
  assert.equal(area.getAttribute("aria-keyshortcuts"), "Control+Enter Meta+Enter");
});

test("with a precise pointer, the hint says the keys and the area announces them", async () => {
  const { area, find } = await typed();
  assert.equal(find("[data-test=composer-hint]")?.textContent, hint);
  assert.equal(area.getAttribute("aria-keyshortcuts"), "Enter Control+Enter Meta+Enter");
});

test("Enter while an input method composes a word sends nothing", async () => {
  const { area, emitted } = await typed();
  assert.equal(press(area, { isComposing: true }).defaultPrevented, false);
  assert.equal(press(area, { keyCode: 229 }).defaultPrevented, false);
  assert.equal(emitted.submit, undefined);
});

test("Enter sends nothing while empty or busy, and adds no line", async () => {
  for (const more of [{ modelValue: "  " }, { busy: true }]) {
    const { area, emitted } = await typed(more);
    assert.equal(press(area, {}).defaultPrevented, true);
    assert.equal(emitted.submit, undefined);
  }
});

test("optional, Enter sends an empty text; files alone send too", async () => {
  const empty = await typed({ modelValue: "", optional: true });
  press(empty.area, {});
  assert.equal(empty.emitted.submit?.length, 1);
  const files = await typed({ modelValue: "", files: [photo] });
  press(files.area, {});
  assert.equal(files.emitted.submit?.length, 1);
});

test("the area starts at its rows (its growth to eight lines is the e2e's: jsdom measures no line)", async () => {
  const { area } = await typed({ rows: 3 });
  assert.equal(area.getAttribute("rows"), "3");
});

test("a browser with no matchMedia is taken for a precise pointer: Enter sends", async () => {
  win.matchMedia = undefined;
  const { find, emitted } = await mount(Composer, { modelValue: "bonjour" });
  press(find("textarea")!, {});
  assert.equal(emitted.submit?.length, 1);
});

test("the hint describes the area, and a key held down sends once", async () => {
  const { area, find, emitted } = await typed();
  const id = find("[data-test=composer-hint]")?.id;
  assert.ok(id);
  assert.equal(area.getAttribute("aria-describedby"), id);
  assert.equal(press(area, { repeat: true }).defaultPrevented, true);
  assert.equal(emitted.submit, undefined);
});
