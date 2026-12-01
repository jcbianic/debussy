import { test } from "node:test";
import assert from "node:assert/strict";
import { cardProposalsStanding, cardProposalsTally } from "./cardProposals.ts";

const P = [
  { id: "P1", line: 3, text: "une seule liste", mark: null },
  { id: "P2", line: 4, text: "pas de courriel", mark: "adjust" as const },
  { id: "P3", line: 5, text: "un export", mark: null },
];
const wait = (index: number, line: number, mark?: "conform" | "adjust", artifact = 7) => ({ index, artifact, line, text: "", ...(mark ? { mark } : {}) });

test("proposals with nothing waiting stand as the deposit marks them, and the open ones are the unmarked", () => {
  const states = cardProposalsStanding(P, [], 7);
  assert.deepEqual(states.map((s) => [s.id, s.mark, s.pending, s.settled]), [["P1", null, null, false], ["P2", "adjust", null, true], ["P3", null, null, false]]);
  assert.deepEqual(cardProposalsTally(states), { total: 3, open: 2 });
});

test("a mark waiting in the buffer on an open proposal settles it, and says where it waits", () => {
  const states = cardProposalsStanding(P, [wait(4, 3, "conform")], 7);
  assert.deepEqual([states[0]!.mark, states[0]!.pending, states[0]!.queued, states[0]!.settled], [null, "conform", 4, true]);
  assert.deepEqual(cardProposalsTally(states), { total: 3, open: 1 });
});

test("a text alone, another artifact's mark or another line's mark settles nothing", () => {
  const states = cardProposalsStanding(P, [wait(0, 3), wait(1, 5, "adjust", 8), wait(2, 6, "adjust")], 7);
  assert.deepEqual(states.map((s) => s.settled), [false, true, false]);
});

test("the last mark waiting on a line is the one that counts", () => {
  const [one] = cardProposalsStanding(P, [wait(0, 3, "conform"), wait(1, 3, "adjust")], 7);
  assert.deepEqual([one!.pending, one!.queued], ["adjust", 1]);
});

test("a text with no proposal has no tally to show", () => {
  assert.deepEqual(cardProposalsTally(cardProposalsStanding([], [wait(0, 3, "conform")], 7)), { total: 0, open: 0 });
});
