// The variables a server's definition names: their names, and « absente » in warn for those `.env.local` gives no value; no variable, nothing drawn.
import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Variables from "./ConnectorVariables.vue";

test("each variable is its name; one with no value in .env.local says absente and is marked", async () => {
  const { findAll } = await mount(Variables, { variables: [{ name: "GITHUB_ORG", present: true }, { name: "GITHUB_TOKEN", present: false }] });
  const pills = findAll("[data-test=connector-variable]");
  assert.deepEqual(pills.map((p) => p.textContent!.trim()), ["GITHUB_ORG", "GITHUB_TOKEN absente"]);
  assert.deepEqual(pills.map((p) => p.hasAttribute("data-absent")), [false, true]);
});

test("a server that names no variable draws nothing", async () => {
  const { find } = await mount(Variables, { variables: [] });
  assert.equal(find("[data-test=connector-variables]"), null);
});
