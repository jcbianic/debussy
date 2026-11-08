import { test } from "node:test";
import assert from "node:assert/strict";
import type { BoardDetail, BoardState, BoardView } from "./boards.ts";
import { boardCardPath, boardCloneText, boardRepositoryText, boardConfigPath, boardDraft, emptyNewBoardCard, boardNavItems, boardPath, boardFileText, boardSources, boardStateLabel, canCreateBoard, emptyNewBoard, toBoardRequest } from "./boards.ts";

const state = (id: string, sources: string[] | null = null, label = id): BoardState => ({ id, label, start: id === "todo", sources, when: "" });
const BOARD: BoardView = {
  id: "flux", name: "Flux", description: "", created_at: "", updated_at: "", requester: "director", start: "todo",
  states: [state("todo", null, "À faire"), state("doing", ["todo"])], columns: [{ id: "all", label: "Tout", states: ["todo", "doing"] }],
  artifacts: [], master: { model: "", instructions: "" }, repository: "acme/p", product: true,
};

test("a new-board form starts empty, and a well-formed id is all it needs", () => {
  assert.deepEqual(emptyNewBoard(), { id: "", name: "", brief: "", repository: "", clone: "" });
  assert.equal(canCreateBoard(emptyNewBoard()), false);
  assert.equal(canCreateBoard({ ...emptyNewBoard(), id: "Mon Board" }), false);
  assert.equal(canCreateBoard({ ...emptyNewBoard(), id: " livraison " }), true);
});

test("the request is the form, trimmed", () => {
  assert.deepEqual(toBoardRequest({ id: " b ", name: " B ", brief: " trois états\n", repository: " acme/b ", clone: " /srv/b " }),
    { id: "b", name: "B", brief: "trois états", repository: "acme/b", clone: "/srv/b" });
});

test("a state is shown by its label, or its id when the board has no such state", () => {
  assert.equal(boardStateLabel(BOARD, "todo"), "À faire");
  assert.equal(boardStateLabel(BOARD, "gone"), "gone");
});

test("whence a state is entered, and the file beside the definition, in words", () => {
  assert.equal(boardSources(state("a")), "depuis tout état");
  assert.equal(boardSources(state("a", ["b", "c"])), "depuis b, c");
  assert.equal(boardSources(state("a", [])), "depuis aucun état");
  for (const status of ["same", "changed", "invalid", "missing"] as const) assert.ok(boardFileText({ path: "", status, problem: "", text: "" }).length > 10);
});

test("the draft is the file's text, or the active definition when there is no file", () => {
  const d = (status: "same" | "missing"): BoardDetail => ({ board: BOARD, definition: "ACTIVE", file: { path: "", status, problem: "", text: status === "same" ? "FILE" : "" },
    clone: { path: "", designated: false, present: false }, master: null, sessions: [] });
  assert.equal(boardDraft(d("same")), "FILE");
  assert.equal(boardDraft(d("missing")), "ACTIVE");
});

test("a board has its page, and each board defined its entry in the sidebar; its configuration is a page of the instance", () => {
  assert.equal(boardPath("flux"), "/boards/flux");
  assert.equal(boardPath("a b"), "/boards/a%20b");
  assert.equal(boardConfigPath("a b"), "/instance/boards/a%20b");
  assert.deepEqual(boardNavItems([BOARD]), [{ id: "board-flux", to: "/boards/flux", match: "/boards/flux", label: "Flux", icon: "i-lucide-kanban", hint: "board flux" }]);
  assert.deepEqual(boardNavItems([]), []);
});

test("a card of the board is seen in it; a card put on it starts empty", () => {
  assert.equal(boardCardPath("le flux", 3), "/boards/le%20flux/cards/3");
  assert.deepEqual(emptyNewBoardCard(), { title: "", brief: "" });
});

test("a board's repository and its clone, in words", () => {
  assert.equal(boardRepositoryText({ ...BOARD, repository: "acme/p", product: true }), "acme/p (le Product de l'instance)");
  assert.equal(boardRepositoryText({ ...BOARD, repository: "acme/site", product: false }), "acme/site");
  assert.match(boardRepositoryText({ ...BOARD, repository: "", product: false }), /^aucun/);
  assert.equal(boardCloneText({ path: "/srv/b", designated: true, present: false }), "chemin désigné — pas encore cloné");
  assert.equal(boardCloneText({ path: "/r/clones/b", designated: false, present: true }), "celui de Debussy, dans le runtime de l'instance — cloné");
  assert.equal(boardCloneText({ path: "", designated: false, present: false }), "nulle part : désignez un chemin");
});
