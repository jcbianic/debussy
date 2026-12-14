import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { BoardFlow } from "../../utils/boards.ts";
import WorkflowWho from "./WorkflowWho.vue";

const st = (id: string, more = {}) => ({ id, label: id, stage: id, start: false, end: "" as const, rank: 0, line: 1, anywhere: false, entry: [], types: [], steward: "", recruits: [], produces: [], ...more });
const verdict = { kind: "decision" as const, label: "V", hand: "director" as const, demandable: [], form: "", forms: [] };
const flow: BoardFlow = {
  states: [st("a", { recruits: ["chopin"], entry: [verdict] }), st("b", { recruits: ["chopin"], steward: "schubert" })],
  edges: [], stages: [], stage_edges: [], flat: true, types: [],
  steward: "beethoven", watch: { agent: "beethoven", stalled: 15 }, unplaced: [],
  agents: ["beethoven", "chopin", "schubert", "tchai"].map((agent) => ({ agent, agent_name: agent.toUpperCase(), has_face: agent !== "chopin", title: "", description: "" })),
};
const props = (more = {}) => ({ flow, lit: "", director: { name: "Jean", face: "/api/director/avatar" }, ...more });

test("the Board Steward and the watch are one face on the whole board, with a mark of each post", async () => {
  const { find, findAll } = await mount(WorkflowWho, props());
  assert.equal(findAll("[data-level=board] .who__agent").length, 1);
  assert.match(find("[data-level=board] .who__agent")!.getAttribute("title")!, /BEETHOVEN/);
  assert.equal(findAll("[data-level=board] .post > span").length, 2);
  assert.match(find("[data-level=board] .post")!.textContent!, /15m/);
});

test("393:C3 the bubble of a face begins with its name and its title", async () => {
  const titled = { ...flow, agents: flow.agents.map((a) => (a.agent === "schubert" ? { ...a, title: "Tech Lead" } : a)) };
  const { find } = await mount(WorkflowWho, props({ flow: titled }));
  assert.match(find("[data-agent=schubert]")!.getAttribute("title")!, /^SCHUBERT, Tech Lead, /);
  assert.match(find("[data-agent=schubert]")!.getAttribute("aria-label")!, /^SCHUBERT, Tech Lead, /);
  assert.match(find("[data-agent=chopin]")!.getAttribute("title")!, /^CHOPIN, /);
});

test("whoever stands on a state is a button, the Director first; a number tells only a recruit that stands on two states or more", async () => {
  const { find, findAll, emitted } = await mount(WorkflowWho, props());
  assert.deepEqual(findAll("[data-level=state] .who__face").map((b) => b.getAttribute("data-agent")), ["dir", "chopin", "schubert"]);
  assert.equal(find("[data-agent=chopin] .who__n")!.textContent, "2");
  assert.equal(find("[data-agent=schubert] .who__n"), null);
  assert.equal(find("[data-agent=chopin] img"), null, "an agent without image has its initial");
  assert.equal(find("[data-agent=chopin] .persona__initial")!.textContent, "C");
  assert.ok(find("[data-agent=dir] .dir .dir__g"), "the Director has his face and his gavel");
  find("[data-agent=schubert]")!.dispatchEvent(new Event("click"));
  assert.deepEqual(emitted.light, [["schubert"]]);
});

test("the agent lit is pressed; a second press is the parent's to read", async () => {
  const { find, set } = await mount(WorkflowWho, props({ lit: "chopin" }));
  assert.equal(find("[data-agent=chopin]")!.getAttribute("aria-pressed"), "true");
  assert.equal(find("[data-agent=schubert]")!.getAttribute("aria-pressed"), "false");
  await set({ lit: "" });
  assert.equal(find("[data-agent=chopin]")!.getAttribute("aria-pressed"), "false");
});

test("a recruit that holds no post and stands on no state is listed apart, as a warning; with none, a zero", async () => {
  const none = await mount(WorkflowWho, props());
  assert.equal(none.find("[data-level=none] .board-who__text")!.textContent, "Sans état");
  assert.equal(none.find("[data-level=none]")!.hasAttribute("data-warn"), false);
  assert.match(none.find("[data-level=none] .who__zero")!.textContent!, /0/);
  const idle = await mount(WorkflowWho, props({ flow: { ...flow, unplaced: ["tchai"] } }));
  assert.equal(idle.find("[data-level=none]")!.hasAttribute("data-warn"), true);
  assert.deepEqual(idle.findAll("[data-level=none] .who__face").map((b) => b.getAttribute("data-agent")), ["tchai"]);
});
