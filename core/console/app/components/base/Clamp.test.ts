import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import Clamp from "./Clamp.vue";

function layout(scroll: number, client: number) {
  const proto = HTMLElement.prototype;
  Object.defineProperty(proto, "scrollHeight", { configurable: true, get: () => scroll });
  Object.defineProperty(proto, "clientHeight", { configurable: true, get: () => client });
  return () => { Reflect.deleteProperty(proto, "scrollHeight"); Reflect.deleteProperty(proto, "clientHeight"); };
}

test("a content longer than its height is held, with a button that unfolds it and folds it back", async () => {
  const undo = layout(400, 120);
  try {
    const { find } = await mount(Clamp, {}, { default: () => "Long" });
    const toggle = find("[data-test=clamp-toggle]") as HTMLButtonElement;
    assert.equal(toggle.getAttribute("aria-expanded"), "false");
    assert.equal(toggle.textContent!.trim(), "Tout afficher");
    assert.equal(find(".clamp")!.getAttribute("data-cut"), "true");
    toggle.click();
    await new Promise((r) => setTimeout(r));
    assert.equal(toggle.getAttribute("aria-expanded"), "true");
    assert.equal(toggle.textContent!.trim(), "Réduire");
    assert.equal(find(".clamp")!.getAttribute("data-cut"), null);
  } finally { undo(); }
});

test("a content that fits has no button and no fade", async () => {
  const undo = layout(80, 80);
  try {
    const { find } = await mount(Clamp, {}, { default: () => "Court" });
    assert.equal(find("[data-test=clamp-toggle]"), null);
    assert.equal(find(".clamp")!.getAttribute("data-cut"), null);
  } finally { undo(); }
});

test("664:C2 `whole` unfolds it all with no button; withdrawn, the button is back", async () => {
  const undo = layout(400, 120);
  try {
    const { find, set } = await mount(Clamp, { whole: false }, { default: () => "Long" });
    await set({ whole: true });
    assert.equal(find(".clamp")!.getAttribute("data-open"), "true");
    assert.equal(find(".clamp")!.getAttribute("data-cut"), null);
    assert.equal(find("[data-test=clamp-toggle]"), null);
    await set({ whole: false });
    assert.equal(find(".clamp")!.getAttribute("data-open"), null);
    assert.equal(find("[data-test=clamp-toggle]")!.getAttribute("aria-expanded"), "false");
  } finally { undo(); }
});
