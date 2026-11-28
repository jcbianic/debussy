import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import LibraryBy from "./LibraryBy.vue";

test("the name of a source is a button that asks to filter by it", async () => {
  const { find, emitted } = await mount(LibraryBy, { source: "acme/s" });
  const by = find("button")!;
  assert.equal(by.textContent, "acme/s");
  assert.equal(by.getAttribute("title"), "Filtrer par acme/s");
  by.dispatchEvent(new Event("click", { bubbles: true }));
  assert.deepEqual(emitted.source, [["acme/s"]]);
});
