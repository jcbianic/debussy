import { test } from "node:test";
import assert from "node:assert/strict";
import type { BoardCard, BoardDetail, BoardState, BoardView } from "./boards.ts";
import { boardColumns, boardDraft, boardFileText, boardSources, boardStrays, boardTargets, canCreateBoard, emptyNewBoard, toBoardRequest } from "./boards.ts";

const state = (id: string, sources: string[] | null = null): BoardState => ({ id, label: id.toUpperCase(), start: id === "todo", sources, when: "" });
const BOARD: BoardView = {
  id: "flux", name: "Flux", description: "", created_at: "", updated_at: "", requester: "director", start: "todo",
  states: [state("todo"), state("doing", ["todo", "review"]), state("review", ["doing"]), state("done", [])],
  columns: [{ id: "backlog", label: "Réserve", states: ["todo"] }, { id: "work", label: "Travail", states: ["doing", "review", "done"] }],
  artifacts: [], master: { model: "", instructions: "" },
};
const card = (id: number, s: string): BoardCard => ({ id, title: `carte ${id}`, state: s, updated_at: "" });

test("a new-board form starts empty, and a well-formed id is all it needs", () => {
  assert.deepEqual(emptyNewBoard(), { id: "", name: "", definition: "" });
  assert.equal(canCreateBoard(emptyNewBoard()), false);
  assert.equal(canCreateBoard({ ...emptyNewBoard(), id: "Mon Board" }), false);
  assert.equal(canCreateBoard({ ...emptyNewBoard(), id: " livraison " }), true);
});

test("the request is the form, trimmed; a blank definition is none", () => {
  assert.deepEqual(toBoardRequest({ id: " b ", name: " B ", definition: "  \n" }), { id: "b", name: "B", definition: "" });
  assert.equal(toBoardRequest({ id: "b", name: "", definition: "[board]\n" }).definition, "[board]\n");
});

test("the cards go to their state, in the columns the board declares", () => {
  const cols = boardColumns(BOARD, [card(3, "doing"), card(2, "todo"), card(1, "doing"), card(4, "gone")]);
  assert.deepEqual(cols.map((c) => [c.id, c.count, c.lanes.map((l) => [l.id, l.cards.map((x) => x.id)])]), [
    ["backlog", 1, [["todo", [2]]]],
    ["work", 2, [["doing", [3, 1]], ["review", []], ["done", []]]],
  ]);
  assert.deepEqual(boardStrays(BOARD, [card(4, "gone"), card(2, "todo"), card(5, "")]).map((c) => c.id), [4, 5]);
});

test("a card is offered the states it may come to from its own", () => {
  assert.deepEqual(boardTargets(BOARD, "todo").map((s) => s.id), ["doing"]);
  assert.deepEqual(boardTargets(BOARD, "doing").map((s) => s.id), ["todo", "review"]);
  assert.deepEqual(boardTargets(BOARD, "gone").map((s) => s.id), ["todo"]);
});

test("whence a state is entered, and the file beside the definition, in words", () => {
  assert.equal(boardSources(state("a")), "depuis tout état");
  assert.equal(boardSources(state("a", ["b", "c"])), "depuis b, c");
  assert.equal(boardSources(state("a", [])), "depuis aucun état");
  for (const status of ["same", "changed", "invalid", "missing"] as const) assert.ok(boardFileText({ path: "", status, problem: "", text: "" }).length > 10);
});

test("the draft is the file's text, or the active definition when there is no file", () => {
  const d = (status: "same" | "missing"): BoardDetail => ({ board: BOARD, definition: "ACTIVE", file: { path: "", status, problem: "", text: status === "same" ? "FILE" : "" }, master: null, sessions: [] });
  assert.equal(boardDraft(d("same")), "FILE");
  assert.equal(boardDraft(d("missing")), "ACTIVE");
});
