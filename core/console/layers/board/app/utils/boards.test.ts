import { test } from "node:test";
import assert from "node:assert/strict";
import type { BoardDetail, BoardPlaced, BoardState, BoardView } from "./boards.ts";
import { boardCanMove, boardDraft, boardFileText, boardMoveText, boardRefusal, boardSources, canCreateBoard, emptyNewBoard, toBoardRequest } from "./boards.ts";

const state = (id: string, sources: string[] | null = null, label = id): BoardState => ({ id, label, start: id === "todo", sources });
const BOARD: BoardView = {
  id: "flux", name: "Flux", description: "", created_at: "", updated_at: "", requester: "director", start: "todo",
  states: [state("todo", null, "À faire"), state("doing", ["todo"])], columns: [{ id: "all", label: "Tout", states: ["todo", "doing"] }],
  artifacts: [], master: { model: "", instructions: "" },
};

test("a new-board form starts empty, and an id is all it needs: its form is the board's rule, judged by the gateway", () => {
  assert.deepEqual(emptyNewBoard(), { id: "", name: "", brief: "" });
  assert.equal(canCreateBoard(emptyNewBoard()), false);
  assert.equal(canCreateBoard({ ...emptyNewBoard(), id: "  " }), false);
  assert.equal(canCreateBoard({ ...emptyNewBoard(), id: "Mon Board" }), true);
  assert.equal(canCreateBoard({ ...emptyNewBoard(), id: " livraison " }), true);
});

test("the request is the form, trimmed", () => {
  assert.deepEqual(toBoardRequest({ id: " b ", name: " B ", brief: " trois états\n" }), { id: "b", name: "B", brief: "trois états" });
});

test("a card's moves are drawn as the brick judged them: a refused one is marked and says why", () => {
  const card = { id: 1, title: "T", brief: "", board: "flux", state: "todo", created_at: "", updated_at: "", requester: "director", archived_at: null };
  const p: BoardPlaced = { card, moves: [{ state: "doing", label: "En cours", refused: "" }, { state: "done", label: "Fait", refused: "pas depuis todo" }] };
  assert.deepEqual([boardRefusal(p, "doing"), boardRefusal(p, "done"), boardRefusal(p, "todo")], ["", "pas depuis todo", ""]);
  assert.deepEqual(p.moves.map(boardMoveText), ["En cours", "Fait (refusé)"]);
  assert.equal(boardCanMove(p), true);
  assert.equal(boardCanMove({ card, moves: [p.moves[1]!] }), false);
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
