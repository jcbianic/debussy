import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import Header from "./Header.vue";

const props = (o: Record<string, unknown> = {}) => ({ crumbs: [{ label: "Sessions" }], narrow: false, open: false, aside: false, asideOpen: false, ...o });

test("the palette's button shows its shortcut, as the keymap binds it, and opens it", async () => {
  const { find, findAll, emitted } = await mount(Header, props({ paletteKeys: ["meta", "K"] }));
  assert.deepEqual(findAll("[data-test=palette-open] kbd").map((k) => k.textContent), ["meta", "K"]);
  (find("[data-test=palette-open]") as HTMLElement).click();
  assert.deepEqual(emitted.palette, [[]]);
});

test("without a shortcut, the button is there all the same", async () => {
  const { find } = await mount(Header, props());
  assert.equal(find("[data-test=palette-open] kbd"), null);
  assert.ok(find("[data-test=palette-open]"));
});
