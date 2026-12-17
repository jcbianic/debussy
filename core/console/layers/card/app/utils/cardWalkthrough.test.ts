import { test } from "node:test";
import assert from "node:assert/strict";
import { cardIsWalkthrough, cardWalkAddress, cardWalkAskAgent, cardWalkQuestion, cardWalkAnchorId, cardWalkStepId, cardWalkthrough, cardWalkthroughActs, type CardWalkthroughDeposit } from "./cardWalkthrough.ts";
import { CHANGES } from "../../test/fixtures.ts";
import type { CardDiff } from "./cards.ts";
import { tongueOf } from "../../../../test/i18n.ts";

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

test("527:C4 a step is validated when the card's `walked` holds its print and none of its anchors moved, and the walk counts them", () => {
  const two = deposit([step({ print: "p1", anchors: [anchor("notes.md", 1, 2)] }), step({ print: "p2", anchors: [anchor("notes.md", 1, 2)] })]);
  const walk = cardWalkthrough(two, diff(), ["p2", "autre"]);
  assert.deepEqual(walk.steps.map((s) => s.validated), [false, true]);
  assert.equal(walk.validated, 1);
  const moved = cardWalkthrough(two, diff([{ artifact: 7, step: 2, anchor: 1 }]), ["p2"]);
  assert.deepEqual(moved.steps.map((s) => s.validated), [false, false], "an outdated anchor is no longer validated");
  assert.equal(cardWalkthrough(two, diff()).validated, 0);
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
  const mark = () => {};
  assert.equal(cardWalkthroughActs(0, 2, go)["card.walkthrough.seen"], undefined, "no act without the region's");
  assert.equal(cardWalkthroughActs(0, 0, go, mark)["card.walkthrough.seen"], undefined, "nor without a step");
  assert.equal(cardWalkthroughActs(1, 2, go, mark)["card.walkthrough.seen"], mark);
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

// A file of two hunks: lines 10–24 (an add at 17, context around) then 40–41, so that the jumps have something to count.
const ctxRows = (from: number, to: number) => Array.from({ length: to - from + 1 }, (_, i) => ({ kind: "ctx" as const, old: from + i, new: from + i, text: `l${from + i}` }));
const BIG = { path: "big.py", nature: "source", kind: "edit", added: 1, removed: 0, truncated: false, comments: [], repository: "app", pull: 0, rows: [
  { kind: "hunk", old: null, new: null, text: "@@ a @@" }, ...ctxRows(10, 16), { kind: "add", old: null, new: 17, text: "neuf" }, ...ctxRows(17, 23).map((r) => ({ ...r, old: r.old, new: r.new + 1 })),
  { kind: "hunk", old: null, new: null, text: "@@ b @@" }, ...ctxRows(40, 41),
] } as unknown as CardDiff["files"][number];
const bigDiff = { card: 42, branch: "card-42", files: [BIG], sources: [], outdated: [] } as CardDiff;
const parts = (a: ReturnType<typeof anchor>, d: CardDiff = bigDiff) => stepsOf(deposit([step({ anchors: [a] })]), d)[0]!.anchors[0]!.parts;

test("458:C6 3 rows stay around the anchor and the rest of its hunk folds into a band that counts them", () => {
  const p = parts(anchor("big.py", 17));
  const kept = p.flatMap((x) => ("row" in x ? [x.row] : []));
  assert.deepEqual(kept, [4, 5, 6, 7, 8, 9, 10]);
  assert.deepEqual(p.filter((x) => "fold" in x), [{ fold: [0, 3], unchanged: true }, { fold: [11, 14], unchanged: true }]);
  assert.equal(p.flatMap((x) => ("row" in x && x.row === 7 ? [x.edge] : []))[0], "only");
});

test("458:C6 a band of only context rows is unchanged, a mixed one is not", () => {
  const mixed = parts(anchor("big.py", 10, 10));   // the add (row 7) is beyond the 3 rows kept, in a run of 3 or more
  assert.equal(mixed.some((x) => "fold" in x && !x.unchanged), true);
});

test("458:C6 a run of one or two rows beyond the 3 kept stays drawn", () => {
  const p = parts(anchor("big.py", 14));   // row 4 is the anchor; before it 4 rows: 1 beyond the 3 kept
  assert.equal(p.some((x) => "fold" in x && x.fold[0] === 0 && x.fold[1] === 0), false);
  assert.equal(p.some((x) => "row" in x && x.row === 0), true);
});

test("458:C6 the jump above counts from the line 1 for the first hunk, below up to the next hunk, and nothing under the last", () => {
  const first = parts(anchor("big.py", 17));
  assert.deepEqual(first[0], { gap: 9 });   // lines 1–9
  assert.deepEqual(first.at(-1), { gap: 15 });   // lines 25–39 between the hunks
  const last = parts(anchor("big.py", 40, 41));
  assert.deepEqual(last[0], { gap: 15 });
  assert.equal(last.some((x) => "gap" in x && x !== last[0]), false);
});

test("458:C6 an anchor on the old side counts on the old numbers", () => {
  const p = parts(anchor("big.py", 16, 16, "old"));
  assert.deepEqual(p[0], { gap: 9 });
  assert.equal(p.some((x) => "row" in x && x.edge === "only"), true);
});

test("527:C2 a step of three anchors on two paths has two files, their lines summed by file and by step, in order of first appearance", () => {
  const w = walk([step({ anchors: [anchor("core/tri.py", 4, 5), anchor("notes.md", 1, 2), anchor("core/tri.py", 5, 5)] })]);
  const s = w.steps[0]!;
  assert.deepEqual(s.files.map((f) => [f.path, f.rank, f.added, f.removed, f.anchors]), [["core/tri.py", 1, 2, 1, [0, 2]], ["notes.md", 2, 2, 0, [1]]]);
  assert.deepEqual([s.added, s.removed], [4, 1]);
});

test("527:C2 a step without anchors has no file", () => {
  assert.deepEqual(walk([step()]).steps[0]!.files, []);
});

test("527:C3 j and k go to the next and the previous file of the step read, and there is no act at the bounds", () => {
  const seen: number[] = [];
  const file = (at: number, of: number) => cardWalkthroughActs(0, 2, () => {}, undefined, { at, of, go: (i) => seen.push(i) });
  file(1, 3)["card.diff.next"]!(); file(1, 3)["card.diff.previous"]!();
  assert.deepEqual(seen, [2, 0]);
  assert.equal(file(0, 3)["card.diff.previous"], undefined);
  assert.equal(file(2, 3)["card.diff.next"], undefined);
  assert.equal(cardWalkthroughActs(0, 2, () => {})["card.diff.next"], undefined, "none without the region's");
});

test("527:C5 an anchor carries the comments already sent on its file's lines, none on the whole file, and none while the diff is unread", () => {
  const line = { text: "Pourquoi ?", at: "2026-11-09T10:00:00Z", actor: "director", actor_name: "director", line: 5, end_line: 5, side: "new", anchor: "", outdated: false };
  const files = CHANGES.map((f) => (f.path === "core/tri.py" ? { ...f, comments: [line, { ...line, line: 0, text: "Fichier" }] } : f));
  const a = cardWalkthrough(deposit([step({ anchors: [anchor("core/tri.py", 5), anchor("notes.md", 1)] })]), { ...diff(), files } as CardDiff).steps[0]!.anchors;
  assert.deepEqual(a[0]!.comments.map((c) => c.text), ["Pourquoi ?"]);
  assert.deepEqual(a[1]!.comments, []);
  assert.deepEqual(cardWalkthrough(deposit([step({ anchors: [anchor("core/tri.py", 5)] })]), null).steps[0]!.anchors[0]!.comments, []);
});

test("527:C6 a file carries the legends of its anchors, the empty ones left out, in order", () => {
  const w = walk([step({ anchors: [{ ...anchor("core/tri.py", 4, 5), legend: "Le verrou saute." }, anchor("notes.md", 1, 2), { ...anchor("core/tri.py", 5, 5), legend: "" }, { ...anchor("core/tri.py", 4, 4), legend: "Et la suite." }] })]);
  assert.deepEqual(w.steps[0]!.files.map((f) => f.legends), [["Le verrou saute.", "Et la suite."], []]);
});

test("548:C2 the address of a step names its rank and its title; of its explanation, « explication »", () => {
  const fr = tongueOf("fr");
  assert.equal(cardWalkAddress({ at: 1, of: 4, title: "Le tri", on: "step" }, fr), "Étape 2/4 « Le tri »");
  assert.equal(cardWalkAddress({ at: 1, of: 4, title: "Le tri", on: "why" }, fr), "Étape 2/4 « Le tri », explication");
});

test("548:C2 the address of lines names the path and the range, the old side said", () => {
  const fr = tongueOf("fr");
  const at = { at: 1, of: 4, title: "Le tri", on: "lines" as const, path: "a.py", side: "new" };
  assert.equal(cardWalkAddress({ ...at, line: 3, end: 5 }, fr), "Étape 2/4 « Le tri » · a.py:3–5");
  assert.equal(cardWalkAddress({ ...at, line: 3, end: 3 }, fr), "Étape 2/4 « Le tri » · a.py:3");
  assert.equal(cardWalkAddress({ ...at, line: 3, end: 5, side: "old" }, fr), "Étape 2/4 « Le tri » · a.py:3–5 (avant)");
});

test("548:C3 a question ends on the rule, once", () => {
  const fr = tongueOf("fr");
  const once = cardWalkQuestion("Étape 1/2 « Un » : pourquoi ?", fr);
  assert.equal(once, "Étape 1/2 « Un » : pourquoi ?\n\nQuestion, pas un retour : réponds, ne modifie rien.");
  assert.equal(cardWalkQuestion(once, fr), once);
});

test("548:C6 the agent asked is the one chosen last, else the architect, else the first", () => {
  const agents = [{ id: "dev", title: "Développeur" }, { id: "arch", title: "Architecte" }];
  assert.equal(cardWalkAskAgent(agents, "dev"), "dev");
  assert.equal(cardWalkAskAgent(agents, "gone"), "arch");
  assert.equal(cardWalkAskAgent(agents, ""), "arch");
  assert.equal(cardWalkAskAgent([agents[0]!], ""), "dev");
  assert.equal(cardWalkAskAgent([], ""), "");
});
