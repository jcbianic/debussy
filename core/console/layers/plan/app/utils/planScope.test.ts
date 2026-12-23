import { test } from "node:test";
import assert from "node:assert/strict";
import { planForm } from "./plan.ts";
import { planCaptureBoard, planScopeOf, planScopes } from "./planScope.ts";

const b = (id: string, group = "", group_rank = 0, more: Record<string, unknown> = {}) => ({ id, name: id.toUpperCase(), group, group_rank, post: false, problem: "", ...more });
const listing = { boards: [b("p", "Debussy", 1), b("q", "Debussy", 1), b("m", "Marketing", 2), b("x"), b("steward", "Debussy", 1, { post: true })] };

test("491:C2 the options are all the boards, each named group with its boards, then each board, posts left out", () => {
  const scopes = planScopes(listing);
  assert.deepEqual(scopes.map((s) => [s.id, s.kind, s.boards]), [
    ["all", "all", []],
    ["group:Debussy", "group", ["p", "q"]],
    ["group:Marketing", "group", ["m"]],
    ["board:p", "board", ["p"]], ["board:q", "board", ["q"]], ["board:m", "board", ["m"]], ["board:x", "board", ["x"]],
  ]);
  assert.deepEqual(planScopes(undefined).map((s) => s.id), ["all"]);
});

test("491:C2 the option in force is the one whose boards are the cut's, in any order; a mix has none", () => {
  const scopes = planScopes(listing);
  assert.equal(planScopeOf({ boards: [] }, scopes)?.id, "all");
  assert.equal(planScopeOf({ boards: ["q", "p"] }, scopes)?.id, "group:Debussy");
  assert.equal(planScopeOf({ boards: ["x"] }, scopes)?.id, "board:x");
  assert.equal(planScopeOf({ boards: ["p", "x"] }, scopes), undefined);
});

test("491:C6 an idea has a board to be born on only in a scope of one board", () => {
  assert.equal(planCaptureBoard({ boards: ["p"] }), "p");
  assert.equal(planCaptureBoard({ boards: ["p", "q"] }), "");
  assert.equal(planCaptureBoard({ boards: [] }), "");
});

test("491:C6 an intake keeps its own board, else takes that of a scope of one board, else has none, and no type is chosen for the Director", () => {
  const boards = [{ id: "a", name: "A", types: [{ id: "t", label: "t" }, { id: "v", label: "v" }] }, { id: "p", name: "P", types: [{ id: "u", label: "u" }] }];
  const bare = { board: "", type: "", brief: "" };
  assert.deepEqual(planForm(bare, boards, []), bare);
  assert.deepEqual(planForm(bare, boards, ["a", "p"]), bare);
  assert.deepEqual(planForm(bare, boards, ["p"]), { board: "p", type: "u", brief: "" }, "a board's only type is no choice");
  assert.deepEqual(planForm(bare, boards, ["a"]), { board: "a", type: "", brief: "" });
  assert.deepEqual(planForm({ board: "a", type: "v", brief: "b" }, boards, ["p"]), { board: "a", type: "v", brief: "b" });
});
