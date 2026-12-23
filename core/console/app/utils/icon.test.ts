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

const LINE = 'fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="2"';
const SOME = [{ name: "debussy:key", body: '<g fill="currentColor"><path d="M0 0"/></g>' }, { name: "lucide:arrow-up", body: `<g ${LINE}><path d="M2 2"/><circle r="1"/></g>` }, { name: "lucide:x", body: `<path ${LINE} d="M1 1"/>` }];
const images = (sheet: string) => [...sheet.matchAll(/^([^{\n]*)\{-webkit-mask-image:url\("data:image\/svg\+xml,([^"]*)"\)\}$/gm)].map((m) => ({ of: m[1]!.replaceAll("\\", ""), svg: decodeURIComponent(m[2]!) }));
/** How far down its image each icon but the first is cut, in icons: a mask at p% sits at p% of what the image has more than the box. */
const places = (sheet: string, squares: number) => [...sheet.matchAll(/^:where\(\.i-([^)]*)\)\{-webkit-mask-position:0 ([\d.]+)%\}$/gm)].map((m) => [m[1]!.replace("\\", ""), Math.round(Number(m[2]) * (squares - 1)) / 100]);

test("the sheet holds every name the sources say, a place each in an image, with no specificity", () => {
  const said = iconsSaid(`<UIcon name="i-lucide-arrow-up" /> icon: open ? "i-lucide-x" : 'i-debussy-key', i-other-x`);
  assert.deepEqual([...said], ["lucide:arrow-up", "lucide:x", "debussy:key"]);
  const sheet = iconSheet(SOME);
  assert.match(sheet, /:where\(\.iconify--sheet\)\{[^}]*background-color:currentColor/);
  assert.doesNotMatch(sheet, /:where\(\.iconify\)/, "an icon Nuxt UI draws takes no ground from the sheet: until its own mask comes, it would be a solid square");
  assert.deepEqual(images(sheet).map((i) => i.of), [":where(.i-debussy:key),:where(.i-lucide:arrow-up),:where(.i-lucide:x)"]);
  assert.deepEqual(places(sheet, 6), [["lucide:arrow-up", 2], ["lucide:x", 4]], "the first is at the top, where the sheet puts them all");
});

test("an image draws each icon in its own square of a column, as its file does: what Lucide says of every icon is said once, and of no other's", () => {
  const line = LINE.replaceAll('"', "'").replace("currentColor", "black");
  assert.equal(images(iconSheet(SOME))[0]!.svg, `<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 144'><g ${line}><g transform='translate(0 48)'><path d='M2 2'/><circle r='1'/></g><path transform='translate(0 96)' d='M1 1'/></g><g transform='translate(0 0)' fill='black'><path d='M0 0'/></g></svg>`);
});

test("the icons go twenty-five an image, in the order given, each in one image alone", () => {
  const many = Array.from({ length: 51 }, (_, i) => ({ name: `lucide:n${i}`, body: `<path ${LINE} d="M${i} 0"/>` }));
  const [first, second, third, ...more] = images(iconSheet(many));
  assert.deepEqual([first, second, third].map((i) => i!.svg.match(/<path/g)!.length), [25, 25, 1]);
  assert.equal(more.length, 0);
  assert.match(second!.of, /^:where\(\.i-lucide:n25\),/);
  assert.match(second!.svg, /<path transform='translate\(0 0\)' d='M25 0'\/>/);
  assert.equal(new Map(places(iconSheet(many), 50) as [string, number][]).get("lucide:n49"), 48);
});
