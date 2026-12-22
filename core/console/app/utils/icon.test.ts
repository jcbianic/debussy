import { test } from "node:test";
import assert from "node:assert/strict";
import { defineComponent, h } from "vue";
import { sharedIcon } from "./icon.ts";
import { mount } from "../../test/mount.ts";

const Full = defineComponent({ props: { name: String }, setup: (p) => () => h("span", { "data-full": p.name }) });
const page = (Icon: ReturnType<typeof sharedIcon>) => defineComponent({ props: { names: { type: Array<string>, required: true } }, setup: (p) => () => h("p", p.names.map((name, i) => h(Icon, { name, key: i }))) });
const drawn = (el: Element | null) => [...el!.children].map((c) => c.getAttribute("data-full") ?? c.className);

test("the first icon of a name is drawn in full, with its CSS; the next ones are its class alone, hidden from a screen reader", async () => {
  const { find } = await mount(page(sharedIcon(Full)), { names: ["i-lucide-x", "i-lucide-x", "i-debussy-key", "i-debussy-key"] });
  assert.deepEqual(drawn(find("p")), ["i-lucide-x", "iconify i-lucide:x", "i-debussy-key", "iconify i-debussy:key"]);
  assert.equal(find(".iconify")!.getAttribute("aria-hidden"), "true");
});

test("drawn again, the first stays the first; an icon that takes a name not drawn yet is its first", async () => {
  const { find, set } = await mount(page(sharedIcon(Full)), { names: ["i-lucide-x", "i-lucide-x"] });
  await set({ names: ["i-lucide-x", "i-lucide-check", "i-lucide-check"] });
  assert.deepEqual(drawn(find("p")), ["i-lucide-x", "i-lucide-check", "iconify i-lucide:check"]);
});

test("an icon of another collection is always drawn in full, and each app (a request, at the server) has its own firsts", async () => {
  const Icon = sharedIcon(Full);
  const one = await mount(page(Icon), { names: ["i-other-x", "i-other-x", "i-lucide-x"] });
  assert.deepEqual(drawn(one.find("p")), ["i-other-x", "i-other-x", "i-lucide-x"]);
  const two = await mount(page(Icon), { names: ["i-lucide-x"] });
  assert.deepEqual(drawn(two.find("p")), ["i-lucide-x"]);
});
