import { test } from "node:test";
import assert from "node:assert/strict";
import { cardIsWalkthrough, cardWalkAnchorId, cardWalkStepId, cardWalkthrough, cardWalkthroughActs, cardWalkthroughNeeds, type CardWalkthroughDeposit } from "./cardWalkthrough.ts";
import { CHANGES } from "../../test/fixtures.ts";
import type { CardDiff } from "./cards.ts";

const stepsOf = (d: CardWalkthroughDeposit, f: CardDiff | null) => cardWalkthrough(d, f).steps;
const anchor = (path: string, line: number, end = line, side = "new") => ({ path, side, line, end });
const step = (over: Record<string, unknown> = {}) => ({ title: "Un", line: 3, why: "Parce que.", attention: "", anchors: [], contexts: [], ...over });
const deposit = (steps: unknown[]) => ({ id: 7, steps }) as unknown as CardWalkthroughDeposit;
const read = (a: ReturnType<typeof anchor>) => stepsOf(deposit([step({ anchors: [a] })]), diff())[0]!.anchors[0]!;
const diff = (outdated: CardDiff["outdated"] = []) => ({ card: 42, branch: "card-42", files: CHANGES, sources: [], outdated }) as CardDiff;

test("457:C4 a range anchored rows exactly its lines, the ones of the other side caught between its ends included", () => {
  assert.deepEqual(read(anchor("core/tri.py", 4, 5)).rows.map((r) => r.text), ["def tri(xs):", "    return xs", "    return sorted(xs)"]);
  assert.deepEqual(read(anchor("core/tri.py", 5, 5)).rows.map((r) => r.text), ["    return sorted(xs)"]);
  assert.deepEqual(read(anchor("core/tri.py", 5, 5, "old")).rows.map((r) => r.text), ["    return xs"]);
});

test("a file or lines the diff no longer holds are no rows", () => {
  assert.equal(read(anchor("absent.py", 1)).state, "missing");
  assert.equal(read(anchor("core/tri.py", 40, 41)).state, "missing");
});

test("457:C4 a step carries its why, its attention and its contexts, and each anchor its rows", () => {
  const [one] = stepsOf(deposit([step({ attention: "Attention.", anchors: [anchor("notes.md", 1, 2)], contexts: [{ lang: "python", path: "a.py", line: 1, end: 1, body: "x" }] })]), diff());
  assert.equal(one!.why, "Parce que.");
  assert.equal(one!.attention, "Attention.");
  assert.equal(one!.contexts.length, 1);
  assert.deepEqual(one!.anchors[0]!.rows.map((r) => r.text), ["un", "deux"]);
  assert.equal(one!.outdated, false);
});

test("457:C5 an anchor named in `outdated` has no rows, and its step is outdated, the other anchors staying fresh", () => {
  const [one] = stepsOf(deposit([step({ anchors: [anchor("notes.md", 1), anchor("core/tri.py", 5)] })]), diff([{ artifact: 7, step: 1, anchor: 1 }]));
  assert.deepEqual(one!.anchors.map((a) => a.state), ["outdated", "rows"]);
  assert.deepEqual(one!.anchors[0]!.rows, []);
  assert.equal(one!.outdated, true);
  assert.equal(stepsOf(deposit([step({ anchors: [anchor("notes.md", 1)] })]), diff([{ artifact: 8, step: 1, anchor: 1 }]))[0]!.outdated, false, "another artifact's");
});

test("while the diff is not read, an anchor is said missing and its step is not outdated", () => {
  const s = deposit([step({ anchors: [anchor("notes.md", 1)] })]);
  assert.equal(stepsOf(s, null)[0]!.anchors[0]!.state, "missing");
  assert.equal(stepsOf(s, null)[0]!.outdated, false, "not read is not outdated");
});

test("a shelf is a walkthrough when its last version holds steps", () => {
  const shelf = (steps: unknown[][]) => ({ versions: steps.map((s) => ({ deposits: [{ steps: s }] })) }) as never;
  assert.equal(cardIsWalkthrough(shelf([[], [step()]])), true);
  assert.equal(cardIsWalkthrough(shelf([[step()], []])), false);
  assert.equal(cardIsWalkthrough(undefined), false);
});

test("the acts go previous and next, undefined at the bounds", () => {
  const seen: number[] = [];
  const go = (to: number) => seen.push(to);
  const mid = cardWalkthroughActs(1, 3, go);
  mid["card.walkthrough.previous"]!(); mid["card.walkthrough.next"]!();
  assert.deepEqual(seen, [0, 2]);
  assert.equal(cardWalkthroughActs(0, 3, go)["card.walkthrough.previous"], undefined);
  assert.equal(cardWalkthroughActs(2, 3, go)["card.walkthrough.next"], undefined);
  assert.equal(cardWalkthroughActs(0, 0, go)["card.walkthrough.next"], undefined);
});

const walk = (steps: unknown[], more: Record<string, unknown> = {}) => cardWalkthrough({ id: 7, preamble: "", commit: "abc1234def", ...more, steps } as unknown as CardWalkthroughDeposit, diff());

test("458:C1 the header counts the steps, the files anchored and the lines anchored, and gives the preamble and the short commit", () => {
  const w = walk([step({ anchors: [anchor("core/tri.py", 4, 5)] }), step({ anchors: [anchor("notes.md", 1, 2), anchor("core/tri.py", 5)] })], { preamble: "Le résumé." });
  assert.equal(w.steps.length, 2);
  assert.equal(w.files, 2);
  assert.equal(w.added, 4, "sorted twice + two notes");
  assert.equal(w.removed, 1, "the del row caught in the first range only");
  assert.equal(w.preamble, "Le résumé.");
  assert.equal(w.commit, "abc1234");
});

test("458:C1 without a preamble it is empty", () => {
  assert.equal(walk([step()]).preamble, "");
  assert.equal(cardWalkthrough({ id: 7, steps: [step()] } as unknown as CardWalkthroughDeposit, null).preamble, "");
});

test("458:C7 an anchor counts the + and − of its anchored rows, and an outdated or missing one counts 0", () => {
  const w = cardWalkthrough({ id: 7, steps: [step({ anchors: [anchor("core/tri.py", 4, 5), anchor("notes.md", 1, 2), anchor("absent.py", 1)] })] } as unknown as CardWalkthroughDeposit, diff([{ artifact: 7, step: 1, anchor: 2 }]));
  assert.deepEqual(w.steps[0]!.anchors.map((a) => [a.added, a.removed]), [[1, 1], [0, 0], [0, 0]]);
  assert.deepEqual([w.added, w.removed, w.files], [1, 1, 3], "the files are those the anchors name, even outdated");
});

test("the ids of a step and of its anchor count from 1", () => {
  assert.equal(cardWalkStepId(0), "etape-1");
  assert.equal(cardWalkAnchorId(1, 0), "etape-2-ancre-1");
});

test("458:C11 the room is asked only on the tab of a walkthrough", () => {
  const groups = [{ types: [{ type: "walk", versions: [{ n: 1, deposits: [{ steps: [{}] }] }] }, { type: "plan", versions: [{ n: 1, deposits: [{}] }] }] }] as unknown as Parameters<typeof cardWalkthroughNeeds>[0];
  assert.ok((cardWalkthroughNeeds(groups, "walk") ?? 0) > 0);
  assert.equal(cardWalkthroughNeeds(groups, "plan"), undefined);
  assert.equal(cardWalkthroughNeeds(groups, "absent"), undefined);
});
