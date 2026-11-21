// What the board layer's utils write for the instance's boards pages (the list, a board's configuration), in the reader's language:
// French is the reference (boards.test.ts, boardWorkflow.test.ts), English is here. Each plural is tried at 0, 1 and 2, in both.
import { test } from "node:test";
import assert from "node:assert/strict";
import { tongueOf } from "../../../../test/i18n.ts";
import { boardCloneText, boardFileText, boardIssueFacts, boardIssueStateText, boardNavItems, boardRepositoryFacts, boardSources, type BoardView } from "./boards.ts";
import { flowFacts } from "./boardWorkflow.ts";

const fr = tongueOf("fr");
const en = tongueOf("en");
const view = (b: object) => b as BoardView;

test("a board's repositories and its clone are said in English", () => {
  const app = { id: "app", repository: "acme/app", product: false, default: true, role: "mobile" }, api = { id: "api", repository: "acme/api", product: true, default: false, role: "" };
  assert.deepEqual(boardRepositoryFacts(view({ repositories: [] }), en), [{ label: "Repository", value: "none: neither its file nor the instance names one", mono: false }]);
  assert.deepEqual(boardRepositoryFacts(view({ repositories: [app, api] }), en), [
    { label: "Repository app", value: "acme/app (default) — mobile", mono: true }, { label: "Repository api", value: "acme/api (the instance's Product)", mono: true }]);
  assert.equal(boardRepositoryFacts(view({ repositories: [] }), fr)[0]!.label, "Dépôt");
  assert.equal(boardCloneText({ path: "/srv/b", designated: true, present: false, repository: "" }, en), "path designated — not cloned yet");
  assert.equal(boardCloneText({ path: "/r", designated: false, present: true, repository: "" }, en), "in the instance's runtime — cloned");
  assert.equal(boardCloneText({ path: "", designated: false, present: false, repository: "" }, en), "nowhere: designate a path");
});

test("an issue, its states and a board's file are said in English", () => {
  const issue = { state: "closed", labels: ["ui"], assignees: ["jc"], milestone: "v5" } as Parameters<typeof boardIssueFacts>[0];
  assert.equal(boardIssueFacts(issue, en), "closed · ui · @jc · milestone v5");
  assert.deepEqual(["open", "closed", "all", "odd"].map((s) => boardIssueStateText(s, en)), ["open", "closed", "open or closed", "odd"]);
  assert.deepEqual(["open", "all"].map((s) => boardIssueStateText(s, fr)), ["ouvertes", "ouvertes ou fermées"]);
  const from = (sources: string[] | null) => ({ sources }) as Parameters<typeof boardSources>[0];
  assert.deepEqual([null, ["a", "b"], []].map((s) => boardSources(from(s), en)), ["from any state", "from a, b", "from no state"]);
  assert.equal(boardFileText({ path: "", status: "changed", problem: "", text: "" }, en), "edited by hand: the engine's next pass adopts it");
  assert.equal(boardFileText({ path: "", status: "same", problem: "x", text: "" }, en), "the active definition, which no longer reads: to repair");
});

test("what a state or a link requires is said in English", () => {
  const state = (id: string, more: object = {}) => ({ id, label: id.toUpperCase(), line: 3, start: false, end: "", anywhere: false, needs: [], types: [], ...more });
  const flow = { states: [state("todo", { start: true }), state("done", { end: "success", needs: ["a deposit", "a verdict"], types: ["task"] })], edges: [{ source: "todo", target: "done", back: true, types: [] }] } as unknown as Parameters<typeof flowFacts>[0];
  assert.deepEqual(flowFacts(flow, "todo", en)!.lines, ["A card is born there.", "It is entered from: no state.", "Nothing is required to enter it."]);
  assert.deepEqual(flowFacts(flow, "done", en)!.lines, ["A card ended there, successfully.", "It is entered from: todo.", "It requires a deposit and a verdict.", "Card types that go through it: task."]);
  assert.deepEqual(flowFacts(flow, "todo>done", en)!.lines, ["A step back.", "No type takes it.", "To enter DONE: a deposit and a verdict."]);
  assert.equal(flowFacts(flow, "todo", fr)!.lines[0], "Une carte y naît.");
});

test("the sidebar's hints and badge agree at 0, 1 and 2, in French and in English", () => {
  const board = { id: "flux", name: "Flux", problem: "", paused: false, group: "", group_rank: 0, is_self: false, icon: "", color: "", states: [], columns: [], post: false } as unknown as BoardView;
  const hint = (n: number, tongue = en) => boardNavItems([board], { boards: { flux: { todo: n } }, awaiting: {} }, tongue)[0]!.hint;
  assert.deepEqual([0, 1, 2].map((n) => hint(n)), ["0 cards", "1 card", "2 cards"]);
  assert.deepEqual([0, 1, 2].map((n) => hint(n, fr)), ["0 carte(s)", "1 carte(s)", "2 carte(s)"]);
  const badge = (n: number, tongue = en) => boardNavItems([board], { boards: { flux: { todo: 3 } }, awaiting: { flux: n } }, tongue)[0]!.badgeLabel;
  assert.deepEqual([1, 2].map((n) => badge(n)), ["1 card awaits you", "2 cards await you"]);
  assert.deepEqual([1, 2].map((n) => badge(n, fr)), ["1 carte vous attend", "2 cartes vous attendent"]);
});

test("the count of boards and the steps of a folded zone agree at 0, 1 and 2, in French and in English", () => {
  const say = (key: "board.list.count" | "board.flow.steps", language: typeof en) => [0, 1, 2].map((n) => (key === "board.list.count" ? language.t("board.list.count", { n }) : language.t("board.flow.steps", { n })));
  assert.deepEqual(say("board.list.count", en), ["0 boards", "1 board", "2 boards"]);
  assert.deepEqual(say("board.list.count", fr), ["0 board(s)", "1 board(s)", "2 board(s)"]);
  assert.deepEqual(say("board.flow.steps", en), ["0 steps", "1 step", "2 steps"]);
  assert.deepEqual(say("board.flow.steps", fr), ["0 étape", "1 étape", "2 étapes"]);
});
