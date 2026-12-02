import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Definition from "./ConnectorDefinition.vue";

test("the command and arguments are in mono, the variables by name, and nothing is editable", async () => {
  const { find, findAll } = await mount(Definition, { command: "npx", args: ["-y", "pkg"], variables: [{ name: "TOKEN", present: false }] });
  assert.match(find("[data-test=connector-command]")!.textContent!, /npx -y pkg/);
  assert.match(find("[data-test=connector-variables]")!.textContent!, /TOKEN absente/);
  assert.equal(findAll("input, textarea, [contenteditable]").length, 0);
});
