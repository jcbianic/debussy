import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import Facts from "./Facts.vue";

test("a fact in the warning tone says so, the others do not", async () => {
  const { findAll } = await mount(Facts, { facts: [{ label: "A", value: 0 }, { label: "B", value: 4, tone: "warn" }] });
  assert.deepEqual(findAll("dd").map((d) => d.getAttribute("data-tone")), [null, "warn"]);
});
