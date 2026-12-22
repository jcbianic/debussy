import { test } from "node:test";
import assert from "node:assert/strict";
import { createSSRApp, h, nextTick } from "vue";
import { renderToString } from "vue/server-renderer";
import { mount } from "../../../test/mount.ts";
import Tip from "./Tip.vue";

const wrapped = { default: () => h("a", { "data-in": "", href: "#", tabindex: "0" }) };
const enter = (el: Element, more = {}) => el.dispatchEvent(Object.assign(new Event("pointerenter"), { pointerType: "mouse", buttons: 0, ...more }));

test("what it wraps is drawn alone, and the tooltip is made when a pointer enters it", async () => {
  const { find, findAll } = await mount(Tip, { text: "Boards", kbds: ["G", "B"], disabled: false }, wrapped);
  assert.deepEqual([find("[data-tip]"), findAll("[data-in]").length], [null, 1]);
  enter(find("[data-in]")!);
  await nextTick();
  assert.equal(find("[data-tip]")!.getAttribute("data-tip"), "Boards");
  assert.equal(find("[data-kbds]")!.getAttribute("data-kbds"), "G B");
  assert.equal(findAll("[data-in]").length, 1);
});

test("never under a finger or a button held down: the press on what it wraps would be lost", async () => {
  const { find } = await mount(Tip, { text: "Boards" }, wrapped);
  const link = find("[data-in]")!;
  enter(link, { pointerType: "touch" });
  enter(link, { buttons: 1 });
  await nextTick();
  assert.deepEqual([find("[data-tip]"), find("[data-in]") === link], [null, true]);
});

test("the keyboard that reaches it makes it and keeps its focus; a focus that is not the keyboard's makes nothing", async () => {
  const { find } = await mount(Tip, { text: "Boards" }, wrapped);
  const link = find("[data-in]") as HTMLElement;
  link.matches = () => false;
  link.focus();
  await nextTick();
  assert.equal(find("[data-tip]"), null);
  link.blur();
  link.matches = (s) => s === ":focus-visible";
  link.focus();
  await nextTick();
  await nextTick();
  assert.ok(find("[data-tip]"));
  assert.ok(document.activeElement === find("[data-in]"), "the focus is given back");
});

test("off, it is never made; disabled, it says nothing and what it wraps stays the same element", async () => {
  const { find, set } = await mount(Tip, { text: "Boards", off: true, disabled: false }, wrapped);
  enter(find("[data-in]")!);
  await nextTick();
  assert.equal(find("[data-tip]"), null);
  await set({ off: false });
  enter(find("[data-in]")!);
  await nextTick();
  const link = find("[data-in]");
  await set({ disabled: true });
  assert.deepEqual([find("[data-tip]")!.hasAttribute("data-disabled"), find("[data-in]") === link], [true, true]);
});

test("a key that comes before the page hydrates changes nothing of what the server drew: off or not, it is drawn the same", async () => {
  const page = (off: boolean) => createSSRApp({ render: () => h("p", [h(Tip, { text: "Compte", off }, wrapped)]) });
  const el = document.createElement("div");
  el.innerHTML = await renderToString(page(true));
  const link = el.querySelector("[data-in]"), said: unknown[] = [], { warn, error } = console;
  console.warn = console.error = (...a: unknown[]) => { said.push(a[0]); };
  const app = page(false);
  try { app.mount(el); await nextTick(); } finally { Object.assign(console, { warn, error }); }
  assert.deepEqual(said.filter((x) => String(x).includes("ydration")), []);
  assert.ok(el.querySelector("[data-in]") === link, "the server's own element");
  app.unmount();
});
