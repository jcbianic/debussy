import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import Tokens from "./Tokens.vue";

test("a token with a kind is a span of its kind, bare text is no span", async () => {
  const { findAll } = await mount(Tokens, { tokens: [{ text: "def", kind: "keyword" }, { text: " f(" }, { text: "1", kind: "number" }, { text: ")" }] });
  assert.deepEqual(findAll("[data-tok]").map((s) => [s.getAttribute("data-tok"), s.textContent]), [["keyword", "def"], ["number", "1"]]);
  assert.equal(findAll("span").length, 2);
});

test("the line is drawn exactly, leading spaces and tabs and a lone space token included", async () => {
  await mount(Tokens, { tokens: [{ text: "\t  " }, { text: "x", kind: "name" }, { text: " " }, { text: "  y  " }] });
  assert.equal(document.body.lastElementChild?.textContent, "\t  x   y  ");
});
