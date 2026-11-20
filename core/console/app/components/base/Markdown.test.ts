import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import Markdown from "./Markdown.vue";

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

test("headings go under the level asked for: `under` shifts them, to h6 at most", async () => {
  const { findAll } = await mount(Markdown, { text: "# Un\n\n## Deux\n\n##### Cinq", under: 3 });
  assert.deepEqual(findAll("h4, h5, h6").map((h) => h.tagName), ["H4", "H5", "H6"]);
  assert.equal(findAll("h3").length, 0);
});
