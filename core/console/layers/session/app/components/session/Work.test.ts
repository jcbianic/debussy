import { test } from "node:test";
import assert from "node:assert/strict";
import { nextTick } from "vue";
import { mount } from "../../../../../test/mount.ts";
import Work from "./Work.vue";

const tool = (name: string, ok = true) => ({ say: "", say_size: 0, say_cut: false, tool: { name, arg: "a.py", output: "", ok, input_size: 0, input_cut: false, output_size: 0, output_cut: false } });
const steps = [{ say: "je lis `a.py`", say_size: 12, say_cut: false, tool: null }, tool("Read"), tool("Bash", false), { say: "je corrige", say_size: 10, say_cut: false, tool: null }];

test("folded, what a run did is one line: counted, its tools summed up", async () => {
  const { find } = await mount(Work, { steps, live: false });
  assert.match(find(".work__line")?.textContent ?? "", /Travail\s*2 remarques · 2 outils · 1 échec\s*Read, Bash/);
  assert.equal(find(".work__steps"), null);
});

test("unfolded, its steps come in order: what it said, drawn, and each tool it called", async () => {
  const { find, findAll } = await mount(Work, { steps, live: false });
  (find(".work__line") as HTMLButtonElement).click();
  await nextTick();
  const items = findAll(".work__steps > li");
  assert.deepEqual(items.map((li) => (li.querySelector("[data-test=tool]") ? "tool" : li.textContent)), ["je lis a.py", "tool", "tool", "je corrige"]);
  assert.equal(items[0]?.querySelector("code")?.textContent, "a.py");
});

test("while the run goes, the line shows the last thing it said; before its first step, nothing", async () => {
  const live = await mount(Work, { steps, live: true });
  assert.match(live.find(".work__line")?.textContent ?? "", /Travaille….*je corrige/);
  const none = await mount(Work, { steps: [], live: true });
  assert.equal(none.find("[data-test=work]"), null);
});

test("a say that is cut ends with the mark, a whole one does not", async () => {
  const cut = { say: "long", say_size: 3100, say_cut: true, tool: null };
  const { find, findAll } = await mount(Work, { steps: [cut, ...steps], live: false });
  (find(".work__line") as HTMLButtonElement).click();
  await nextTick();
  (find("[data-test=say-more]") as HTMLButtonElement).click();
  await nextTick();
  assert.deepEqual(findAll(".work__steps .cut").map((m) => m.textContent?.replace(/\s/g, " ")), ["coupé ici · 4 sur 3 100 car."]);
});

test("a cut tool or say, unfolded, asks for its step by the run's number and its place; the read of that step goes down to it", async () => {
  const cutTool = { ...tool("Write"), tool: { ...tool("Write").tool, input_cut: true, input_size: 4812 } };
  const cutSay = { say: "long", say_size: 3100, say_cut: true, tool: null };
  const reads = { "2:1": { state: "whole", step: { i: 1, say: "", tool: { name: "Write", input: { file_path: "a.py" }, output: "fait", ok: true, at: "" } } } };
  const { find, findAll, emitted } = await mount(Work, { steps: [cutSay, cutTool], live: false, n: 2, reads });
  (find(".work__line") as HTMLButtonElement).click();
  await nextTick();
  (find(".call__line") as HTMLButtonElement).click();
  await nextTick();
  assert.deepEqual(emitted.unfold, [[2, 1]]);   // already read whole: it asks all the same, the region knows whether the step changed
  assert.equal(find("[data-test=output-block] pre")?.textContent, "fait");
  assert.equal(findAll("[data-test=say-more]").length, 1);   // a cut say always folds
});

test("a step not read yet asks, and Réessayer asks again, each with the run and the step", async () => {
  const cutTool = { ...tool("Write"), tool: { ...tool("Write").tool, input_cut: true, input_size: 4812 } };
  const { find, emitted } = await mount(Work, { steps: [steps[0], cutTool], live: false, n: 2, reads: { "2:1": { state: "down" } } });
  (find(".work__line") as HTMLButtonElement).click();
  await nextTick();
  (find(".call__line") as HTMLButtonElement).click();
  await nextTick();
  (find("[data-test=retry]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.retry, [[2, 1]]);
  const fresh = await mount(Work, { steps: [steps[0], cutTool], live: false, n: 2, reads: {} });
  (fresh.find(".work__line") as HTMLButtonElement).click();
  await nextTick();
  (fresh.find(".call__line") as HTMLButtonElement).click();
  assert.deepEqual(fresh.emitted.unfold, [[2, 1]]);
});
