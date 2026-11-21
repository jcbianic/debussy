import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import type { Component } from "vue";
import Table from "./Table.vue";

test("a column's hint is read on its header, and a column without one has none", async () => {
  const columns = [{ id: "a", label: "A", hint: "ce que A veut dire" }, { id: "b", label: "B" }];
  const { findAll } = await mount(Table as unknown as Component, { rows: [{ a: 1, b: 2 }], columns, rowKey: () => 1 });
  const [a, b] = findAll("th");
  assert.equal(a!.getAttribute("title"), "ce que A veut dire");
  assert.equal(b!.getAttribute("title"), null);
});
