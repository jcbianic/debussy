import { test } from "node:test";
import assert from "node:assert/strict";
import { h } from "vue";
import { mount } from "../../../test/mount.ts";
import { nuxt, reset } from "../../../test/nuxt.ts";
import Markdown from "./Markdown.vue";
import MarkdownBlock from "./MarkdownBlock.vue";
import type { MdUnit } from "../../utils/markdown.ts";

test("a text is drawn as its elements: headings under the page's, lists, code, tables", async () => {
  const { find, findAll } = await mount(Markdown, { text: "# Titre\n\n1. **un**\n2. `deux`\n\n```\na < b\n```\n\n| a | b |\n|---|---|\n| 1 | 2 |" });
  assert.equal(find("h3")?.textContent, "Titre");
  assert.deepEqual(findAll("ol > li").map((li) => [li.firstElementChild?.tagName, li.textContent]), [["STRONG", "un"], ["CODE", "deux"]]);
  assert.equal(find("pre code")?.textContent, "a < b");
  assert.deepEqual(findAll("td").map((td) => td.textContent), ["1", "2"]);
});

test("what the text holds of HTML stays text, and a link opens apart", async () => {
  const { find } = await mount(Markdown, { text: "<script>alert(1)</script> <img src=x onerror=alert(1)> [doc](https://example.org)" });
  assert.equal(find("script"), null);
  assert.equal(find("img"), null);
  assert.match(find("p")?.textContent ?? "", /<script>alert\(1\)<\/script>/);
  const a = find("a");
  assert.deepEqual([a?.getAttribute("href"), a?.getAttribute("target"), a?.getAttribute("rel")], ["https://example.org", "_blank", "noopener noreferrer"]);
});

test("a list starting at another number than one says so", async () => {
  const { find } = await mount(Markdown, { text: "3. trois\n4. quatre" });
  assert.equal(find("ol")?.getAttribute("start"), "3");
});

const HEADINGS = "## A\n\ntexte [voir](#a)\n\n## B";

test("without `outlined`, the headings carry no id and an internal link stays text", async () => {
  const { find, findAll } = await mount(Markdown, { text: HEADINGS });
  assert.deepEqual(findAll("h4").map((h) => [h.getAttribute("id"), h.getAttribute("tabindex")]), [[null, null], [null, null]]);
  assert.equal(find("a"), null);
  assert.equal(find("p")?.textContent, "texte voir");
});

test("with `outlined`, the headings carry their id, and an internal link leads to one, in place, keeping the query", async () => {
  reset();
  nuxt.route.query = { f: "2" };
  const { find, findAll, unmount } = await mount(Markdown, { text: HEADINGS, outlined: true });
  assert.deepEqual(findAll("h4").map((h) => [h.getAttribute("id"), h.getAttribute("tabindex")]), [["md-a", "-1"], ["md-b", "-1"]]);
  const a = find("p a");
  assert.deepEqual([a?.getAttribute("href"), a?.getAttribute("target"), a?.hasAttribute("data-replace")], ["?f=2#md-a", null, true]);
  unmount();   // it would otherwise follow the next test's address
});

test("the section the address names is brought up once the text is there, only once, and put back while the page settles", async () => {
  reset();
  const brought: Element[] = [];
  const was = { scroll: Element.prototype.scrollIntoView, resize: globalThis.ResizeObserver };
  Element.prototype.scrollIntoView = function (this: Element) { brought.push(this); };
  let settle = () => {};
  globalThis.ResizeObserver = class { constructor(notify: () => void) { settle = notify; } observe() { } disconnect() { } } as never;
  try {
    nuxt.route.hash = "#md-b";
    const { set, unmount } = await mount(Markdown, { text: "…", outlined: true });
    assert.equal(brought.length, 0);
    await set({ text: HEADINGS });
    assert.deepEqual(brought.map((el) => el.id), ["md-b"]);
    assert.equal(document.activeElement?.id, "md-b");
    await set({ text: HEADINGS });
    assert.equal(brought.length, 1);
    settle();
    assert.deepEqual(brought.map((el) => el.id), ["md-b", "md-b"]);
    unmount();
  } finally { Element.prototype.scrollIntoView = was.scroll; globalThis.ResizeObserver = was.resize; }
});

test("a text that scrolls inside its page is put back on its line when the text itself moves, not only the document (card 459: the document never scrolls)", async () => {
  reset();
  const observed: Element[] = [];
  const was = { scroll: Element.prototype.scrollIntoView, resize: globalThis.ResizeObserver };
  Element.prototype.scrollIntoView = function () { };
  globalThis.ResizeObserver = class { observe(el: Element) { observed.push(el); } disconnect() { } } as never;
  try {
    nuxt.route.hash = "#md-b";
    const { find, unmount } = await mount(Markdown, { text: HEADINGS, outlined: true });
    assert.ok(observed.includes(document.documentElement), "the document");
    assert.ok(observed.some((el) => el === find(".md")), "the text itself: what moves above its heading moves it, with the document still");
    unmount();
  } finally { Element.prototype.scrollIntoView = was.scroll; globalThis.ResizeObserver = was.resize; }
});

test("headings go under the level asked for: `under` shifts them, to h6 at most", async () => {
  const { findAll } = await mount(Markdown, { text: "# Un\n\n## Deux\n\n##### Cinq", under: 3 });
  assert.deepEqual(findAll("h4, h5, h6").map((h) => h.tagName), ["H4", "H5", "H6"]);
  assert.equal(findAll("h3").length, 0);
});

test("the slot unit draws the text unit by unit, given the lines of each block and each item, and without it the text is one document", async () => {
  const source = "# T\n\npara\nsuite\n\n- a\n  - b\n- c\n\n```\nx\n```";
  const plain = await mount(Markdown, { text: source });
  const { findAll } = await mount(Markdown, { text: source }, {
    unit: (p: { from: number; to: number; unit: MdUnit; under: number }) => h("div", { class: "u" }, [`${p.from}-${p.to}`, h(MarkdownBlock, { block: p.unit.block, under: p.under, unit: p.unit })]),
  } as never);
  assert.deepEqual(findAll(".u").map((e) => e.firstChild?.textContent), ["1-1", "3-4", "6-6", "7-7", "8-8", "10-12"]);
  assert.deepEqual(findAll(".u > :is(h3, p, ul, pre)").map((e) => e.tagName), ["H3", "P", "UL", "UL", "UL", "PRE"]);
  assert.equal(findAll(".u ul[data-depth='1']").length, 1);
  assert.equal(findAll(".u ul[data-end]").length, 1);
  assert.equal(plain.find(".u"), null);
  assert.equal(plain.findAll("li").length, 3);
});

test("the slot unit is told which unit is the first and which the last", async () => {
  const ends = { unit: (p: { from: number; first: boolean; last: boolean }) => h("i", `${p.from}${p.first ? " first" : ""}${p.last ? " last" : ""}`) } as never;
  assert.deepEqual((await mount(Markdown, { text: "un\n\ndeux\n\ntrois" }, ends)).findAll("i").map((e) => e.textContent), ["1 first", "3", "5 last"]);
  assert.deepEqual((await mount(Markdown, { text: "seul" }, ends)).findAll("i").map((e) => e.textContent), ["1 first last"]);
});

test("`page` makes the root a page to read, as one document or unit by unit; without it the class stays as it was", async () => {
  const unit = { unit: (p: { unit: MdUnit; under: number }) => h(MarkdownBlock, { block: p.unit.block, under: p.under, unit: p.unit }) } as never;
  assert.equal((await mount(Markdown, { text: "a", page: true })).find(".md")?.className, "md md--page");
  assert.equal((await mount(Markdown, { text: "a", page: true }, unit)).find(".md-units")?.className, "md-units md--page");
  assert.equal((await mount(Markdown, { text: "a" })).find(".md")?.className, "md");
  assert.equal((await mount(Markdown, { text: "a" }, unit)).find(".md-units")?.className, "md-units");
});

test("a fence in a language the shell knows is drawn in colour, any other as plain text", async () => {
  const py = await mount(Markdown, { text: "```py\ndef f(): return 1\n```" });
  assert.equal(py.find("pre")?.getAttribute("data-lang"), "py");
  assert.deepEqual(py.findAll("pre [data-tok]").map((s) => s.textContent), ["def", "f", "return", "1"]);
  assert.equal(py.find("pre code")?.textContent, "def f(): return 1");
  for (const fence of ["```rust\nfn f() -> u8 { 1 }\n```", "```\ndef f(): return 1\n```"]) {
    const plain = await mount(Markdown, { text: fence });
    assert.equal(plain.findAll("[data-tok]").length, 0);
    assert.equal(plain.find("pre code")?.textContent, fence.split("\n")[1]);
  }
});

test("329:C7 a fenced block in a list item is drawn as code inside its li, and the text after the list is a paragraph", async () => {
  const { find, findAll } = await mount(Markdown, { text: "1. Lancer :\n   ```bash\n   pnpm test\n\n   pnpm lint\n   ```\n2. Vérifier\n\nFin." });
  assert.equal(find("ol > li pre code")?.textContent, "pnpm test\n\npnpm lint");
  assert.deepEqual(findAll("ol > li").map((li) => li.querySelectorAll("pre").length), [1, 0]);
  assert.equal(find("p")?.textContent, "Fin.");
});
