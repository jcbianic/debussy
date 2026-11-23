import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import Role from "./Role.vue";

test("the role is drawn on one line and its description is the tooltip", async () => {
  const { find } = await mount(Role, { title: "Product Owner", description: "Tient le backlog.\nTranche." });
  const el = find("[data-test=role]")!;
  assert.equal(el.textContent!.trim(), "Product Owner");
  assert.equal(el.getAttribute("title"), "Tient le backlog.\nTranche.");
});

test("a role without description has no tooltip", async () => {
  const { find } = await mount(Role, { title: "Designer", description: "" });
  assert.equal(find("[data-test=role]")!.hasAttribute("title"), false);
});

test("without a role, nothing is drawn, whatever the description", async () => {
  const { find } = await mount(Role, { title: "", description: "orpheline" });
  assert.equal(find("[data-test=role]"), null);
});
