import { test } from "node:test";
import assert from "node:assert/strict";
import { nextTick } from "vue";
import { mount } from "../../../../../test/mount.ts";
import { stubClipboard } from "../../../../../test/clipboard.ts";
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

// Unfolding to read whole (341, T3): the region reads, the presenter shows the state it is given and asks with `unfold`.
const cutTool = { ...base, input_cut: true, input_size: 4812, output: "y".repeat(2000), output_size: 7412, output_cut: true };
const whole = { i: 1, say: "", tool: { name: "Write", input: { file_path: "/w/a.py", mode: "w", content: "x\n".repeat(300) }, output: "y".repeat(7412), ok: true, at: "" } };
const unfoldIn = async (props: Record<string, unknown>) => {
  const m = await mount(Tool, { tool: cutTool, ...props });
  (m.find(".call__line") as HTMLButtonElement).click();
  await nextTick();
  return m;
};

test("341:C1 unfolding a cut call asks for the whole once; a call that is whole asks nothing", async () => {
  const cut = await unfoldIn({});
  assert.equal(cut.emitted.unfold!.length, 1);
  const none = await unfoldIn({ tool: base });
  assert.equal(none.emitted.unfold, undefined);
});

test("the line of a call has no chevron", async () => {
  const { find } = await mount(Tool, { tool: cutTool });
  assert.equal(find(".call__line [class*=chevron]"), null);
  assert.equal(find(".call__line")!.querySelectorAll("svg, [class*=icon]").length <= 2, true);
});

test("341:C2 read whole, it shows the input as pairs and blocks and the whole output, each with Copier, and no cut mark", async () => {
  const { find, findAll } = await unfoldIn({ read: { state: "whole", step: whole } });
  assert.deepEqual(findAll(".kv dt").map((d) => d.textContent), ["file_path", "mode"]);
  assert.equal(find("[data-test=input-block] pre")?.textContent, "x\n".repeat(300));
  assert.equal(find("[data-test=output-block] pre")?.textContent?.length, 7412);
  assert.equal(findAll("[data-test=copy]").length, 2);
  assert.equal(findAll(".cut").length, 0);
});

test("Copier copies the text of its block", async () => {
  const { find } = await unfoldIn({ read: { state: "whole", step: whole } });
  const written = await stubClipboard(() => (find("[data-test=output-block] [data-test=copy]") as HTMLButtonElement).click());
  assert.equal(written[0]?.length, 7412);
});

test("while it is read, the extract stays, marked, with no Copier; the loading mark comes only when slow", async () => {
  const reading = await unfoldIn({ read: { state: "reading" } });
  assert.deepEqual(reading.findAll(".cut").map((m) => m.textContent?.replace(/\s/g, " ")), ["coupé ici · 2 000 sur 7 412 car."]);   // the input is a skeleton, its size said
  assert.match(reading.find("[data-test=input-skeleton]")?.textContent ?? "", /Entrée\s*4,8 k car\./);
  assert.equal(reading.find("[data-test=copy]"), null);
  assert.equal(reading.find("[data-test=loading]"), null);
  const slow = await unfoldIn({ read: { state: "slow" } });
  assert.ok(slow.find("[data-test=loading]"));
  assert.equal(slow.find("[data-test=copy]"), null);
});

test("a Hub that does not answer says so with Réessayer, which asks again; the extract stays marked", async () => {
  const { find, findAll, emitted } = await unfoldIn({ read: { state: "down" } });
  assert.match(find("[data-test=read-down]")?.textContent ?? "", /Hub ne répond pas/);
  (find("[data-test=retry]") as HTMLButtonElement).click();
  assert.equal(emitted.retry!.length, 1);
  assert.equal(findAll(".cut").length, 2);
});

test("a stream that is gone says that only the extract remains, and the extract stays marked", async () => {
  const { find, findAll } = await unfoldIn({ read: { state: "gone" } });
  assert.match(find("[data-test=read-gone]")?.textContent ?? "", /seul l'extrait reste/);
  assert.equal(find("[data-test=retry]"), null);
  assert.equal(findAll(".cut").length, 2);
});

test("341:B3 a call already read whole still asks at each unfolding: the region decides whether the step changed since", async () => {
  const m = await unfoldIn({ read: { state: "whole", step: whole } });
  (m.find(".call__line") as HTMLButtonElement).click();
  await nextTick();
  (m.find(".call__line") as HTMLButtonElement).click();
  await nextTick();
  assert.equal(m.emitted.unfold!.length, 2);
});

test("341:B3 an output that arrives while the call is open is never hidden: the call asks again, and shows the extract meanwhile", async () => {
  const running = { ...cutTool, output: "", output_size: 0, output_cut: false };
  const m = await unfoldIn({ tool: running, read: { state: "whole", step: { ...whole, tool: { ...whole.tool, output: "" } } } });
  assert.equal(m.emitted.unfold!.length, 1);
  assert.equal(m.find("[data-test=output-block]"), null);
  // the run answers: the light view now carries the output (the region's read of the step is no longer the step's)
  await m.set({ tool: { ...running, output: "fini", output_size: 4 }, read: { state: "reading", step: whole } });
  assert.equal(m.emitted.unfold!.length, 2);
  assert.equal(m.find("[data-test=tool-output]")?.textContent, "fini");
  // read again: the whole output replaces the extract
  await m.set({ read: { state: "whole", step: { ...whole, tool: { ...whole.tool, output: "fini" } } } });
  assert.equal(m.find("[data-test=output-block]") !== null, true);
});
