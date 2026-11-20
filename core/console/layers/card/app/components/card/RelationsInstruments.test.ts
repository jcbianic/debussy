import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { relationsFixture } from "../../../../../test/relations.ts";
import RelationsInstruments from "./RelationsInstruments.vue";

const { instruments } = relationsFixture;
const click = (el: Element | null) => el!.dispatchEvent(new Event("click", { bubbles: true }));
const base = { name: "card-42", kind: "tools", read: instruments(), command: null, tool: null };

test("the tools are listed with their calls: the run, the argument, and a failed call marked", async () => {
  const { find, findAll } = await mount(RelationsInstruments, base);
  assert.equal(find("[data-test=instruments-head]")!.textContent, "Outils de card-42");
  assert.deepEqual(findAll("[data-test=instruments-tool]").map((e) => e.getAttribute("data-tool")), ["Bash", "Read"]);
  const bash = find("[data-test=instruments-tool][data-tool=Bash]")!;
  assert.equal(bash.querySelectorAll("[data-test=instruments-call]").length, 5);
  assert.match(bash.querySelector("[data-test=instruments-call]")!.textContent!, /run 1.*sed -n 1p a/);
  assert.equal(bash.querySelectorAll("[data-test=instruments-call][data-failed]").length, 1);
});

test("the commands of Bash are a filter: a click on one keeps its calls, a second click lets go", async () => {
  const { find, findAll, emitted, set } = await mount(RelationsInstruments, base);
  assert.deepEqual(findAll("[data-test=instruments-command]").map((b) => b.textContent), ["sed ×3", "grep ×2"]);
  click(find("[data-test=instruments-command][data-command=sed]"));
  assert.deepEqual(emitted.command, [["sed"]]);
  await set({ command: "sed" });
  assert.equal(find("[data-test=instruments-command][data-command=sed]")!.getAttribute("aria-pressed"), "true");
  assert.equal(findAll("[data-test=instruments-tool][data-tool=Bash] [data-test=instruments-call]").length, 3);
  click(find("[data-test=instruments-command][data-command=sed]"));
  assert.deepEqual(emitted.command!.at(-1), [null]);
  assert.equal(find("[data-test=instruments-tool][data-tool=Read] [data-test=instruments-command]"), null, "only Bash has commands");
});

test("the tool chosen on the graph is the one that is open", async () => {
  const { find } = await mount(RelationsInstruments, { ...base, tool: "Read" });
  assert.equal(find("[data-test=instruments-tool][data-tool=Read]")!.hasAttribute("open"), true);
  assert.equal(find("[data-test=instruments-tool][data-tool=Bash]")!.hasAttribute("open"), false);
});

test("the skills are listed with their activations and when", async () => {
  const { find, findAll } = await mount(RelationsInstruments, { ...base, kind: "skills" });
  assert.equal(find("[data-test=instruments-head]")!.textContent, "Skills de card-42");
  assert.equal(findAll("[data-test=instruments-skill]").length, 1);
  assert.match(find("[data-test=instruments-skill]")!.textContent!, /tdd.*2 activations/);
});

test("the states: being read, unreadable, no tool called, no skill activated", async () => {
  const text = async (o: object) => (await mount(RelationsInstruments, { ...base, ...o })).find("[data-test=instruments-empty]")?.textContent;
  assert.equal(await text({ read: undefined }), "Les outils se lisent…");
  assert.equal(await text({ read: instruments({ readable: false, tools: [] }) }), "outils illisibles");
  assert.equal(await text({ read: instruments({ tools: [] }) }), "aucun outil appelé");
  assert.equal(await text({ read: instruments({ skills: [] }), kind: "skills" }), "aucun skill activé par card-42");
  assert.equal(await text({}), undefined);
  assert.equal(await text({ read: instruments({ readable: false }) }), undefined, "what was read is listed all the same");
});
