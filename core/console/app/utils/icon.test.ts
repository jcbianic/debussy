import { test } from "node:test";
import assert from "node:assert/strict";
import { defineComponent, h } from "vue";
import { iconSheet, iconsSaid } from "../../modules/icons/sheet.mjs";
import { mount } from "../../test/mount.ts";
import { plainIcon } from "./icon.ts";

const Full = defineComponent({ props: { name: String }, setup: (p) => () => h("span", { "data-full": p.name }) });
const Icon = plainIcon(Full, new Set(["lucide:x", "debussy:key"]));

test("an icon of the build's sheet is a span and its class, hidden from a screen reader; another is drawn in full", async () => {
  const { find, set } = await mount(defineComponent({ props: { names: { type: Array<string>, required: true } }, setup: (p) => () => h("p", p.names.map((name, i) => h(Icon, { name, key: i }))) }), { names: ["i-lucide-x", "i-debussy-key", "i-lucide-rare", "i-other-x"] });
  const drawn = () => [...find("p")!.children].map((c) => c.getAttribute("data-full") ?? c.className);
  assert.deepEqual(drawn(), ["iconify iconify--sheet i-lucide:x", "iconify iconify--sheet i-debussy:key", "i-lucide-rare", "i-other-x"]);
  assert.equal(find(".iconify")!.getAttribute("aria-hidden"), "true");
  await set({ names: ["i-lucide-rare", "i-lucide-x"] });
  assert.deepEqual(drawn(), ["i-lucide-rare", "iconify iconify--sheet i-lucide:x"]);
});

test("the sheet holds every name the sources say, one mask each, with no specificity", () => {
  const said = iconsSaid(`<UIcon name="i-lucide-arrow-up" /> icon: open ? "i-lucide-x" : 'i-debussy-key', i-other-x`);
  assert.deepEqual([...said], ["lucide:arrow-up", "lucide:x", "debussy:key"]);
  const sheet = iconSheet([{ name: "lucide:x", body: '<path stroke="currentColor" d="M1 1"/>' }]);
  assert.match(sheet, /background-color:currentColor/);
  assert.doesNotMatch(sheet, /:where\(\.iconify\)/, "an icon Nuxt UI draws takes no ground from the sheet: until its own mask comes, it would be a solid square");
  assert.match(sheet, /:where\(\.i-lucide\\:x\)\{--svg:url\("data:image\/svg\+xml,%3Csvg [^"]*stroke='black' d='M1 1'\/%3E%3C\/svg%3E"\)\}/);
});
