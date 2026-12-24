import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import Disclosure from "./Disclosure.vue";
import { createSSRApp, h } from "vue";
import { renderToString } from "vue/server-renderer";

test("the head says whether it is open and which body it controls; the body carries that id", async () => {
  const { find } = await mount(Disclosure, { label: "Détail" }, { default: () => "Le corps" });
  const head = find("button")!;
  assert.equal(head.getAttribute("aria-expanded"), "false");
  const controls = head.getAttribute("aria-controls");
  assert.ok(controls);
  (head as HTMLElement).click();
  await new Promise((r) => setTimeout(r, 0));
  assert.equal(head.getAttribute("aria-expanded"), "true");
  assert.equal(find(".disclosure__body")!.id, controls);
});

const pointer = async (fine: boolean) => {
  const before = window.matchMedia;
  window.matchMedia = ((query: string) => ({ matches: fine && query.includes("fine") })) as never;
  try {
    const m = await mount(Disclosure, { label: "Détail", shortcut: "c" });
    return { attribute: m.find("button")!.getAttribute("aria-keyshortcuts"), key: m.find("kbd")?.textContent ?? null };
  } finally { window.matchMedia = before; }
};

test("a shortcut is told to assistive tech whatever the pointer, and drawn only for a precise one", async () => {
  assert.deepEqual(await pointer(true), { attribute: "c", key: "c" });
  assert.deepEqual(await pointer(false), { attribute: "c", key: null });
});

test("the server draws the key: it does not come after the page", async () => {
  assert.match(await renderToString(createSSRApp({ render: () => h(Disclosure, { label: "Détail", shortcut: "c" }) })), /<kbd[^>]*>c<\/kbd>/);
});

test("with no shortcut, there is neither the attribute nor a key", async () => {
  const { find } = await mount(Disclosure, { label: "Détail" });
  assert.equal(find("button")!.getAttribute("aria-keyshortcuts"), null);
  assert.equal(find("kbd"), null);
});
