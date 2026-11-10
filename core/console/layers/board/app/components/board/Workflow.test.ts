import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { BoardFlow } from "../../utils/boards.ts";
import Workflow from "./Workflow.vue";
import WorkflowFacts from "./WorkflowFacts.vue";

const st = (id: string, rank: number, more = {}) => ({ id, label: id.toUpperCase(), start: false, end: "" as const, rank, line: 3 + rank * 2, anywhere: false, needs: [], types: ["work"], ...more });
const flow: BoardFlow = {
  states: [st("a", 0, { start: true }), st("b", 1, { needs: ["un artefact « X »"] }), st("c", 2, { types: [] })],
  edges: [{ source: "a", target: "b", types: ["work"], back: false }, { source: "b", target: "c", types: [], back: false }],
  types: [{ id: "work", label: "Travail", states: ["a", "b"] }],
};
const props = (more = {}) => ({ flow, problem: "", selected: "", type: "", ...more });

test("a box per state and a link per `from`; clicking a box selects it, clicking it again lets it go", async () => {
  const { find, findAll, emitted, set } = await mount(Workflow, props());
  assert.equal(findAll(".board-flow__node").length, 3);
  assert.equal(findAll(".board-flow__link").length, 2);
  find("[data-test=board-flow-state-b]")!.dispatchEvent(new Event("click"));
  find('[data-test="board-flow-link-a>b"] .board-flow__hit')!.dispatchEvent(new Event("click"));
  assert.deepEqual(emitted.select, [["b"], ["a>b"]]);
  await set({ selected: "b" });
  find("[data-test=board-flow-state-b]")!.dispatchEvent(new Event("click"));
  assert.deepEqual(emitted.select!.at(-1), [""]);
  assert.equal(find("[data-test=board-flow-state-b]")!.getAttribute("aria-pressed"), "true");
});

test("a card type lights its path only", async () => {
  const { find } = await mount(Workflow, props({ type: "work" }));
  assert.equal(find("[data-test=board-flow-state-c]")!.hasAttribute("data-lit"), false);
  assert.equal(find("[data-test=board-flow-state-a]")!.hasAttribute("data-lit"), true);
});

test("a draft that does not read says why over the last drawing; with none, there is nothing to draw", async () => {
  const { find } = await mount(Workflow, props({ problem: "board.states : vide" }));
  assert.match(find("[data-test=board-flow-problem]")!.textContent!, /board\.states : vide/);
  assert.ok(find("svg"));
  const none = await mount(Workflow, props({ flow: null }));
  assert.equal(none.find("svg"), null);
  assert.ok(none.find("[data-test=board-flow-none]"));
});

test("the selection says what it takes and leads to its place in the text", async () => {
  const { find, emitted, set } = await mount(WorkflowFacts, { flow, selected: "" });
  assert.match(find("[data-test=board-flow-facts]")!.textContent!, /Cliquez un état/);
  await set({ selected: "b" });
  assert.match(find("[data-test=board-flow-facts]")!.textContent!, /Il faut un artefact « X »/);
  find("[data-test=board-flow-reveal]")!.dispatchEvent(new Event("click"));
  assert.deepEqual(emitted.reveal, [[5]]);
});
