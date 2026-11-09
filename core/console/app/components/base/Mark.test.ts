import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import Mark from "./Mark.vue";

test("a mark draws its icon on the tile of its tint, as big as an icon by default, and hides from a screen reader", async () => {
  const { find, set } = await mount(Mark, { icon: "i-lucide-rocket", tint: "teal" });
  const mark = find(".mark")!;
  assert.deepEqual([mark.getAttribute("data-tint"), mark.getAttribute("data-size"), mark.getAttribute("aria-hidden")], ["teal", "s", "true"]);
  assert.equal(find(".mark__icon")!.getAttribute("data-icon"), "i-lucide-rocket");
  await set({ size: "l" });
  assert.equal(mark.getAttribute("data-size"), "l");
});

test("without a tint, the neutral tile", async () => {
  const { find } = await mount(Mark, { icon: "i-lucide-kanban" });
  assert.equal(find(".mark")!.getAttribute("data-tint"), null);
  assert.equal(find(".mark__icon")!.getAttribute("data-icon"), "i-lucide-kanban");
});
