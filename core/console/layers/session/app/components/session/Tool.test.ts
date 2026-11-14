import { test } from "node:test";
import assert from "node:assert/strict";
import { nextTick } from "vue";
import { mount } from "../../../../../test/mount.ts";
import Tool from "./Tool.vue";

test("a tool call is one line, a connector's under its connector, a failure said", async () => {
  const { find } = await mount(Tool, { tool: { name: "mcp__github__create_pull_request", arg: "{\"base\": \"main\"}", output: "boom", ok: false } });
  assert.equal(find(".call__name")?.textContent, "github · create_pull_request");
  assert.equal(find(".call__failed")?.textContent, "échec");
  assert.equal(find("[data-test=tool-output]"), null);
});

test("unfolded, it shows what it was given and what it answered, whole", async () => {
  const { find } = await mount(Tool, { tool: { name: "Bash", arg: "uv run pytest\n-q", output: "13 passed", ok: true } });
  (find(".call__line") as HTMLButtonElement).click();
  await nextTick();
  assert.equal(find(".tool-arg")?.textContent, "uv run pytest\n-q");
  assert.equal(find("[data-test=tool-output]")?.textContent, "13 passed");
});
