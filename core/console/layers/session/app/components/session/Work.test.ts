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
  assert.deepEqual(findAll(".work__steps .cut").map((m) => m.textContent?.replace(/\s/g, " ")), ["coupé ici · 4 sur 3 100 car."]);
});
