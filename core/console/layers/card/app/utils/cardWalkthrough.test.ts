import { test } from "node:test";
import assert from "node:assert/strict";
import { cardIsWalkthrough, cardWalkthroughActs, cardWalkthroughSteps, type CardWalkthroughDeposit } from "./cardWalkthrough.ts";
import { CHANGES } from "../../test/fixtures.ts";
import type { CardDiff } from "./cards.ts";

const anchor = (path: string, line: number, end = line, side = "new") => ({ path, side, line, end });
const step = (over: Record<string, unknown> = {}) => ({ title: "Un", line: 3, why: "Parce que.", attention: "", anchors: [], contexts: [], ...over });
const deposit = (steps: unknown[]) => ({ id: 7, steps }) as unknown as CardWalkthroughDeposit;
const read = (a: ReturnType<typeof anchor>) => cardWalkthroughSteps(deposit([step({ anchors: [a] })]), diff())[0]!.anchors[0]!;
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
  const [one] = cardWalkthroughSteps(deposit([step({ attention: "Attention.", anchors: [anchor("notes.md", 1, 2)], contexts: [{ lang: "python", path: "a.py", line: 1, end: 1, body: "x" }] })]), diff());
  assert.equal(one!.why, "Parce que.");
  assert.equal(one!.attention, "Attention.");
  assert.equal(one!.contexts.length, 1);
  assert.deepEqual(one!.anchors[0]!.rows.map((r) => r.text), ["un", "deux"]);
  assert.equal(one!.outdated, false);
});

test("457:C5 an anchor named in `outdated` has no rows, and its step is outdated, the other anchors staying fresh", () => {
  const [one] = cardWalkthroughSteps(deposit([step({ anchors: [anchor("notes.md", 1), anchor("core/tri.py", 5)] })]), diff([{ artifact: 7, step: 1, anchor: 1 }]));
  assert.deepEqual(one!.anchors.map((a) => a.state), ["outdated", "rows"]);
  assert.deepEqual(one!.anchors[0]!.rows, []);
  assert.equal(one!.outdated, true);
  assert.equal(cardWalkthroughSteps(deposit([step({ anchors: [anchor("notes.md", 1)] })]), diff([{ artifact: 8, step: 1, anchor: 1 }]))[0]!.outdated, false, "another artifact's");
});

test("an anchor the diff read does not hold, or a diff not read, is said out of the reading", () => {
  const s = deposit([step({ anchors: [anchor("absent.py", 1)] })]);
  assert.equal(cardWalkthroughSteps(s, diff())[0]!.anchors[0]!.state, "missing");
  assert.equal(cardWalkthroughSteps(s, null)[0]!.anchors[0]!.state, "missing");
  assert.equal(cardWalkthroughSteps(s, diff())[0]!.outdated, false, "outside the reading is not outdated");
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
