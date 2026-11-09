import { test } from "node:test";
import assert from "node:assert/strict";
import type { BoardDetail, BoardPlaced, BoardState, BoardView } from "./boards.ts";
import { boardCanMove, boardCloneText, boardRepositoryText, boardCardPath, boardConfigPath, boardNavItems, boardPath, emptyNewBoardCard, boardDraft, boardFileText, boardMoveText, boardOutcomeText, boardRefusal, boardSources, boardTypeLabel, canAskBoardType, canCreateBoard, emptyNewBoard, emptyNewBoardType, toBoardRequest, toBoardTypeRequest } from "./boards.ts";

const state = (id: string, sources: string[] | null = null, label = id): BoardState => ({ id, label, start: id === "todo", sources, outcome: "" });
const BOARD: BoardView = {
  id: "flux", name: "Flux", description: "", created_at: "", updated_at: "", requester: "director",
  states: [state("todo", null, "À faire"), state("doing", ["todo"])], columns: [{ id: "all", label: "Tout", states: ["todo", "doing"] }],
  artifacts: [], master: { model: "", instructions: "" }, repository: "acme/p", product: true, types: [], problem: "",
};

test("a new-board form starts empty, and an id is all it needs: its form is the board's rule, judged by the gateway", () => {
  assert.deepEqual(emptyNewBoard(), { id: "", name: "", brief: "", repository: "", clone: "" });
  assert.equal(canCreateBoard(emptyNewBoard()), false);
  assert.equal(canCreateBoard({ ...emptyNewBoard(), id: "  " }), false);
  assert.equal(canCreateBoard({ ...emptyNewBoard(), id: "Mon Board" }), true);
  assert.equal(canCreateBoard({ ...emptyNewBoard(), id: " livraison " }), true);
});

test("the request is the form, trimmed", () => {
  assert.deepEqual(toBoardRequest({ id: " b ", name: " B ", brief: " trois états\n", repository: " acme/b ", clone: " /srv/b " }),
    { id: "b", name: "B", brief: "trois états", repository: "acme/b", clone: "/srv/b" });
});

test("a card's moves are drawn as the brick judged them: a refused one is marked and says why", () => {
  const card = { id: 1, title: "T", brief: "", board: "flux", type: "carte", state: "todo", created_at: "", updated_at: "", requester: "director", archived_at: null };
  const p: BoardPlaced = { card, outcome: "", moves: [{ state: "doing", label: "En cours", refused: "" }, { state: "done", label: "Fait", refused: "pas depuis todo" }] };
  assert.deepEqual([boardRefusal(p, "doing"), boardRefusal(p, "done"), boardRefusal(p, "todo")], ["", "pas depuis todo", ""]);
  assert.deepEqual(p.moves.map(boardMoveText), ["En cours", "Fait (refusé)"]);
  assert.equal(boardCanMove(p), true);
  assert.equal(boardCanMove({ card, outcome: "", moves: [p.moves[1]!] }), false);
});

test("whence a state is entered, and the file beside the definition, in words", () => {
  assert.equal(boardSources(state("a")), "depuis tout état");
  assert.equal(boardSources(state("a", ["b", "c"])), "depuis b, c");
  assert.equal(boardSources(state("a", [])), "depuis aucun état");
  assert.deepEqual(["success", "failure", ""].map((o) => boardOutcomeText(o as BoardState["outcome"])), [" · une carte y finit, réussie", " · une carte y finit, échouée", ""]);
  for (const status of ["same", "changed", "invalid", "missing"] as const) assert.ok(boardFileText({ path: "", status, problem: "", text: "" }).length > 10);
});

test("the draft is the file's text, or the active definition when there is no file", () => {
  const d = (status: "same" | "missing"): BoardDetail => ({ board: BOARD, definition: "ACTIVE", file: { path: "", status, problem: "", text: status === "same" ? "FILE" : "" },
    clone: { path: "", designated: false, present: false }, master: null, sessions: [] });
  assert.equal(boardDraft(d("same")), "FILE");
  assert.equal(boardDraft(d("missing")), "ACTIVE");
});

test("a board has its page and its configuration, each board defined its entry in the sidebar, and its cards are seen in it", () => {
  assert.equal(boardPath("a b"), "/boards/a%20b");
  assert.equal(boardConfigPath("a b"), "/instance/boards/a%20b");
  assert.equal(boardCardPath("le flux", 3), "/boards/le%20flux/cards/3");
  assert.deepEqual(boardNavItems([BOARD]), [{ id: "board-flux", to: "/boards/flux", match: "/boards/flux", label: "Flux", icon: "i-lucide-kanban", hint: "board flux" }]);
  assert.deepEqual(boardNavItems([]), []);
  assert.deepEqual(emptyNewBoardCard(), { title: "", brief: "", type: "" });
});

test("a board's repository and its clone, in words", () => {
  assert.equal(boardRepositoryText({ ...BOARD, repository: "acme/p", product: true }), "acme/p (le Product de l'instance)");
  assert.equal(boardRepositoryText({ ...BOARD, repository: "acme/site", product: false }), "acme/site");
  assert.match(boardRepositoryText({ ...BOARD, repository: "", product: false }), /^aucun/);
  assert.equal(boardCloneText({ path: "/srv/b", designated: true, present: false }), "chemin désigné — pas encore cloné");
  assert.equal(boardCloneText({ path: "/r/clones/b", designated: false, present: true }), "celui de Debussy, dans le runtime de l'instance — cloné");
  assert.equal(boardCloneText({ path: "", designated: false, present: false }), "nulle part : désignez un chemin");
});

test("a type asked for needs an id, is sent trimmed, and a card's type is said by its label", () => {
  assert.equal(canAskBoardType(emptyNewBoardType()), false);
  assert.deepEqual(toBoardTypeRequest({ id: " analyse ", label: " Analyse ", brief: " Une question. " }), { id: "analyse", label: "Analyse", brief: "Une question." });
  const types = [{ id: "rapide", label: "Rapide", description: "", states: ["todo"], birth: "todo", sources: {}, success: ["todo"], failure: [] }];
  assert.deepEqual([boardTypeLabel(types, "rapide"), boardTypeLabel(types, "gone"), boardTypeLabel(types, "")], ["Rapide", "gone", ""]);
  assert.equal(emptyNewBoardCard().type, "");
});
