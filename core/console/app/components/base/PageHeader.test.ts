import { test } from "node:test";
import assert from "node:assert/strict";
import { h } from "vue";
import { mount } from "../../../test/mount.ts";
import PageHeader from "./PageHeader.vue";

const slot = (text: string, tag = "span") => () => h(tag, text);

test("without tools, the description sits under the title and the header has one level", async () => {
  const { find } = await mount(PageHeader, {}, { title: slot("Board"), description: slot("About it", "p"), actions: slot("Act") });
  const head = find("header.page-head")!;
  assert.equal(head.hasAttribute("data-tools"), false);
  assert.equal(find(".page-head__main p")!.textContent, "About it");
  assert.equal(find(".page-head__below"), null);
});

test("with tools, a second level holds the description then the tools, apart from the title and the actions", async () => {
  const { find } = await mount(PageHeader, {}, { title: slot("Board"), description: slot("About it", "p"), actions: slot("Act"), tools: slot("Tools") });
  assert.equal(find("header.page-head")!.hasAttribute("data-tools"), true);
  assert.equal(find(".page-head__main p"), null);
  const below = find(".page-head__below")!;
  assert.equal(below.querySelector("p")!.textContent, "About it");
  assert.equal(below.querySelector(".page-head__tools")!.textContent, "Tools");
  assert.equal(find(".page-head__actions")!.textContent, "Act");
});

test("tools kept: the header says so (data-tools=\"kept\"), and still holds the tools; otherwise the compact header drops them", async () => {
  const slots = { title: slot("Library"), description: slot("About it", "p"), actions: slot("Act"), tools: slot("Tools") };
  const kept = await mount(PageHeader, { keepTools: true }, slots);
  assert.equal(kept.find("header.page-head")!.getAttribute("data-tools"), "kept");
  assert.equal(kept.find(".page-head__tools")!.textContent, "Tools");
  const plain = await mount(PageHeader, {}, slots);
  assert.equal(plain.find("header.page-head")!.getAttribute("data-tools"), "");
});
