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

test("352:C5 a remote server shows its url, its transport and its header templates, never a command", async () => {
  const { find } = await mount(Definition, { command: "", args: [], variables: [], url: "https://mcp.example.com/mcp", transport: "http", headers: { Authorization: "Bearer ${TOKEN}" } });
  assert.match(find("[data-test=connector-url]")!.textContent!, /https:\/\/mcp\.example\.com\/mcp/);
  assert.match(find("[data-test=connector-url]")!.textContent!, /http/);
  assert.match(find("[data-test=connector-headers]")!.textContent!, /Authorization: Bearer \$\{TOKEN\}/);
  assert.equal(find("[data-test=connector-command]"), null);
});
