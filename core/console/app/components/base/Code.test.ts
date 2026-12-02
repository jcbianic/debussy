import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import Code from "./Code.vue";

test("a block is drawn byte for byte: its lines, an empty one, the indentation", async () => {
  const text = "def f():\n\n\treturn  1\n  # fin\n";
  const { find } = await mount(Code, { text, of: "py" });
  assert.equal(find("pre code")?.textContent, text);
});

test("a language it knows is coloured, one it does not is not", async () => {
  const coloured = await mount(Code, { text: "def f(): pass", of: "py" });
  assert.ok(coloured.findAll("[data-tok=keyword]").length >= 2);
  const raw = await mount(Code, { text: "def f(): pass", of: "rust" });
  assert.equal(raw.findAll("[data-tok]").length, 0);
  assert.equal(raw.find("pre code")?.textContent, "def f(): pass");
});
