import { test } from "node:test";
import assert from "node:assert/strict";
import { nextTick } from "vue";
import { mount } from "../../../../../test/mount.ts";
import Tool from "./Tool.vue";

test("a tool call is one line, a connector's under its connector, a failure said", async () => {
  const { find } = await mount(Tool, { tool: { name: "mcp__github__create_pull_request", arg: "{\"base\": \"v5\"}", output: "boom", ok: false } });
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

const base = { name: "Write", arg: "/w/a.py", output: "", ok: true, input_size: 4812, input_cut: false, output_size: 0, output_cut: false };

test("341:C3 a line whose input is cut carries a pill with its whole size; whole, none", async () => {
  const cut = await mount(Tool, { tool: { ...base, input_cut: true } });
  assert.match(cut.find(".cut-pill")?.textContent ?? "", /4,8 k car\./);
  const whole = await mount(Tool, { tool: base });
  assert.equal(whole.find(".cut-pill"), null);
});

test("unfolded, a cut input says so with its whole size, and a cut output says how much it shows of how much", async () => {
  const { find, findAll } = await mount(Tool, { tool: { ...base, input_cut: true, output: "y".repeat(2000), output_size: 7412, output_cut: true } });
  (find(".call__line") as HTMLButtonElement).click();
  await nextTick();
  const marks = findAll(".cut").map((m) => m.textContent?.replace(/\s/g, " "));
  assert.deepEqual(marks, ["entrée abrégée · 4,8 k car. au total", "coupé ici · 2 000 sur 7 412 car."]);
});

test("an extract with emoji is counted in code points, so its cut is never silent", async () => {
  const { find, findAll } = await mount(Tool, { tool: { ...base, output: "😀".repeat(2000), output_size: 2010, output_cut: true } });
  (find(".call__line") as HTMLButtonElement).click();
  await nextTick();
  assert.match(findAll(".cut").at(-1)?.textContent ?? "", /2\s000\ssur\s2\s010/);
});

test("an output that is whole has no mark", async () => {
  const { find, findAll } = await mount(Tool, { tool: { ...base, output: "ok", output_size: 2 } });
  (find(".call__line") as HTMLButtonElement).click();
  await nextTick();
  assert.equal(findAll(".cut").length, 0);
});
