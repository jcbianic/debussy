import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { BoardDetail, BoardView } from "../../utils/boards.ts";
import Rail from "./Rail.vue";

const BOARD: BoardView = {
  id: "flux", name: "Flux", description: "", created_at: "", updated_at: "", requester: "director", problem: "",
  states: [
    { id: "todo", label: "À faire", start: true, sources: null, outcome: "" },
    { id: "done", label: "Fait", start: false, sources: ["todo"], outcome: "success" },
  ],
  columns: [], artifacts: [], master: { model: "", instructions: "" }, repository: "", product: false,
  types: [{ id: "rapide", label: "Rapide", description: "Un petit changement.", states: ["todo", "done"], birth: "todo", sources: {}, success: ["done"], failure: [] }],
};
const detail = (board: BoardView): BoardDetail => ({
  board, definition: "", file: { path: "", status: "same", problem: "", text: "" }, clone: { path: "", designated: false, present: false }, master: null, sessions: [],
});
const props = (board = BOARD) => ({ detail: detail(board), busy: false, failure: "", message: "" });

test("the rail says where a card finishes and draws each card type with its path", async () => {
  const { find } = await mount(Rail, props());
  assert.match(find("[data-test=board-rules]")!.textContent!, /depuis todo · une carte y finit, réussie/);
  const types = find("[data-test=board-types]")!.textContent!;
  assert.match(types, /Rapide/);
  assert.match(types, /todo → done/);
  assert.match(types, /Un petit changement\./);
  assert.equal(find("[data-test=board-no-type]"), null);
});

test("a board without a card type says it takes no card", async () => {
  const { find } = await mount(Rail, props({ ...BOARD, types: [] }));
  assert.equal(find("[data-test=board-types]"), null);
  assert.match(find("[data-test=board-no-type]")!.textContent!, /aucune carte ne s'y pose/);
});
