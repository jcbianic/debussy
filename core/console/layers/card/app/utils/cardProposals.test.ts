import { test } from "node:test";
import assert from "node:assert/strict";
import { cardLineMarks, cardProposalsStanding, cardProposalsTally } from "./cardProposals.ts";

const P = [
  { id: "P1", line: 3, text: "une seule liste", mark: null, version: 0, was: null, note: "" },
  { id: "P2", line: 4, text: "pas de courriel", mark: "adjust" as const, version: 0, was: null, note: "" },
  { id: "P3", line: 5, text: "un export", mark: null, version: 0, was: null, note: "" },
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

test("a reworded proposal is to be judged again: it counts as open, and a mark waiting on it settles it", () => {
  const reworded = [{ id: "P3", line: 5, text: "un export en CSV", mark: null, version: 1, was: "adjust" as const, note: "pas de courriel" }];
  const [again] = cardProposalsStanding(reworded, [], 7);
  assert.deepEqual([again!.rejudge, again!.settled, again!.was, again!.note, again!.version], [true, false, "adjust", "pas de courriel", 1]);
  assert.deepEqual(cardProposalsTally([again!]), { total: 1, open: 1 });
  const [done] = cardProposalsStanding(reworded, [wait(0, 5, "conform")], 7);
  assert.deepEqual([done!.rejudge, done!.settled], [false, true]);
});

test("a proposal that keeps its mark from an earlier version is settled and says which", () => {
  const [kept] = cardProposalsStanding([{ id: "P1", line: 3, text: "un", mark: "conform", version: 1, was: null, note: "" }], [], 7);
  assert.deepEqual([kept!.rejudge, kept!.settled, kept!.version], [false, true, 1]);
});

const sentOn = (line: number, mark: "conform" | "adjust" | null, anchor = "x") => ({ line, mark, anchor });

test("329:C1 cardLineMarks gives, by line, the last mark sent and the last one waiting, bare or not", () => {
  const marks = cardLineMarks(
    [sentOn(2, "conform"), sentOn(2, "adjust"), sentOn(3, null), sentOn(4, "conform")],
    [wait(0, 2, "conform"), wait(1, 2, "adjust"), wait(2, 4, "conform"), wait(3, 4), wait(4, 6, "conform", 8)],
    7,
  );
  assert.deepEqual(marks.get(2), { mark: "adjust", pending: "adjust", queued: 1, bare: true });
  assert.deepEqual(marks.get(4), { mark: "conform", pending: "conform", queued: 2, bare: true });
  assert.equal(marks.get(3), undefined, "a comment with no mark stands for nothing");
  assert.equal(marks.get(6), undefined, "another artifact's mark does not count");
});

test("329:C1 a waiting mark with words or a file is not bare, so a second ✓ leaves it alone", () => {
  const talk = { index: 0, artifact: 7, line: 2, text: "Pourquoi ?", mark: "conform" as const };
  const photo = { index: 1, artifact: 7, line: 3, text: "", mark: "conform" as const, files: [new File(["x"], "a.png")] };
  const marks = cardLineMarks([], [talk, photo], 7);
  assert.equal(marks.get(2)!.bare, false);
  assert.equal(marks.get(3)!.bare, false);
});
