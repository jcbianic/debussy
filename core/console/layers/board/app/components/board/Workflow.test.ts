import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { BoardFlow } from "../../utils/boards.ts";
import Workflow from "./Workflow.vue";
import WorkflowFacts from "./WorkflowFacts.vue";

const st = (id: string, rank: number, more = {}) => ({ id, label: id.toUpperCase(), stage: id, start: false, end: "" as const, rank, line: 3 + rank * 2, anywhere: false, entry: [], types: ["work"], ...more });
const flow: BoardFlow = {
  states: [st("a", 0, { start: true }), st("b", 1, { entry: [{ kind: "artifact" as const, label: "X", hand: "handler" as const, demandable: [] }] }), st("c", 2, { types: [] })],
  edges: [{ source: "a", target: "b", types: ["work"], back: false }, { source: "b", target: "c", types: [], back: false }],
  types: [{ id: "work", label: "Travail", states: ["a", "b"] }],
  flat: true,
  stages: ["a", "b", "c"].map((id) => ({ id, label: id.toUpperCase(), states: [id] })),
  stage_edges: [{ source: "a", target: "b", types: ["work"], back: false }, { source: "b", target: "c", types: [], back: false }],
};
// The same board, its states grouped in two big steps: a and b, then c.
const grouped: BoardFlow = {
  ...flow,
  states: flow.states.map((s) => ({ ...s, stage: s.id === "c" ? "two" : "one" })),
  flat: false,
  stages: [{ id: "one", label: "Un", states: ["a", "b"] }, { id: "two", label: "Deux", states: ["c"] }],
  stage_edges: [{ source: "one", target: "two", types: [], back: false }],
};
const props = (more = {}) => ({ flow, problem: "", selected: "", type: "", folded: [], ...more });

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

test("the lock stays on a state whose entry holds a condition, and only there", async () => {
  const { find } = await mount(Workflow, props());
  assert.match(find("[data-test=board-flow-state-b]")!.textContent!, /🔒/);
  assert.doesNotMatch(find("[data-test=board-flow-state-a]")!.textContent!, /🔒/);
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
  assert.match(find("[data-test=board-flow-facts]")!.textContent!, /Pour y entrer, le handler : un artefact « X »/);
  find("[data-test=board-flow-reveal]")!.dispatchEvent(new Event("click"));
  assert.deepEqual(emitted.reveal, [[5]]);
});

test("a flat board has no zone to fold; a grouped one is unfolded by default, a zone per big step", async () => {
  assert.equal((await mount(Workflow, props())).findAll(".board-flow__zone").length, 0);
  const { find, findAll } = await mount(Workflow, props({ flow: grouped }));
  assert.deepEqual(findAll(".board-flow__zone").map((z) => [z.getAttribute("data-folded"), z.textContent!.replace(/[▾▸]/, "").trim()]), [[null, "Un"], [null, "Deux"]]);
  assert.equal(findAll(".board-flow__node").length, 3);
  assert.equal(find("[data-test=board-flow-fold-one]")!.getAttribute("aria-expanded"), "true");
  assert.equal(find('[data-test="board-flow-link-stage:one>two"]'), null);
});

test("a zone folds and unfolds with its button; folded, it is a box of its steps with the links aggregated and named", async () => {
  const { find, findAll, emitted, set } = await mount(Workflow, props({ flow: grouped }));
  find("[data-test=board-flow-fold-one]")!.dispatchEvent(new Event("click"));
  assert.deepEqual(emitted.fold, [["one"]]);
  await set({ folded: ["one"] });
  assert.equal(find("[data-test=board-flow-zone-one]")!.getAttribute("data-folded"), "true");
  assert.equal(find("[data-test=board-flow-fold-one]")!.getAttribute("aria-expanded"), "false");
  assert.match(find("[data-test=board-flow-zone-one]")!.textContent!, /2 étapes/);
  assert.deepEqual(findAll(".board-flow__node").map((n) => n.getAttribute("data-test")), ["board-flow-state-c"]);
  assert.ok(find('[data-test="board-flow-link-stage:one>two"]'), "the link out of a folded zone is the aggregated one");
  assert.equal(find('[data-test="board-flow-link-stage:one>two"] .board-flow__hit'), null, "which nothing selects");
  assert.equal(find('[data-test="board-flow-link-stage:one>two"]')!.getAttribute("aria-label"), "Un vers Deux");
  find("[data-test=board-flow-fold-one]")!.dispatchEvent(new Event("click"));
  assert.deepEqual(emitted.fold!.at(-1), ["one"]);
});
