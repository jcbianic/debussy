import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import CurtainPreview from "./CurtainPreview.vue";

test("closed: nothing is drawn", async () => {
  const { find } = await mount(CurtainPreview, { open: false });
  assert.equal(find("[data-test=curtain-preview]"), null);
});

test("open: the waiting curtain (down), full screen, with nothing to retry", async () => {
  const { find } = await mount(CurtainPreview, { open: true });
  assert.equal(find("[data-test=curtain-preview] .curtain-host")!.getAttribute("data-state"), "down");
  assert.equal(find("[data-test=curtain-preview] button"), null);
});

test("Escape closes it", async () => {
  const { emitted } = await mount(CurtainPreview, { open: true });
  window.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape" }));
  assert.deepEqual(emitted["update:open"], [[false]]);
});

test("a click closes it; another key does not", async () => {
  const { find, emitted } = await mount(CurtainPreview, { open: true });
  window.dispatchEvent(new KeyboardEvent("keydown", { key: "a" }));
  assert.equal(emitted["update:open"], undefined);
  (find("[data-test=curtain-preview]") as HTMLElement).click();
  assert.deepEqual(emitted["update:open"], [[false]]);
});

test("closed: Escape is not listened to", async () => {
  const { emitted } = await mount(CurtainPreview, { open: false });
  window.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape" }));
  assert.equal(emitted["update:open"], undefined);
});
