import { test } from "node:test";
import assert from "node:assert/strict";
import { cardDiffMove, cardDiffSaidText } from "./cardDiffMove.ts";
import { cardDiffContents } from "./cardDiffContents.ts";
import type { CardChange, CardDiffSource } from "./cards.ts";

const file = (path: string, nature: CardChange["nature"] = "source"): CardChange => ({ path, nature, kind: "edit", added: 1, removed: 0, rows: [], truncated: false, comments: [], repository: "app" });
const FILES = [file("core/cli/a.py"), file("core/console/b.vue"), file("core/domain/c.py"), file("core/domain/d.lock", "generated")];
const contents = (filter = "", done: readonly string[] = []) => cardDiffContents(FILES, [{ repository: "app" } as CardDiffSource], { by: "module", filter, toggled: new Set(), queue: [], seen: (f) => done.includes(f.path) });
const at = (path: string | null) => ({ open: FILES.find((f) => f.path === path) ?? null });

test("a file step follows the order shown and stops at the ends, saying which end", () => {
  const c = contents();
  assert.equal(cardDiffMove(c, at("core/cli/a.py"), { file: 1 }).to?.path, "core/console/b.vue");
  assert.equal(cardDiffMove(c, at("core/domain/c.py"), { file: -1 }).to?.path, "core/console/b.vue");
  assert.deepEqual(cardDiffMove(c, at("core/domain/c.py"), { file: 1 }), { to: null, row: null, said: "last" });
  assert.deepEqual(cardDiffMove(c, at("core/cli/a.py"), { file: -1 }), { to: null, row: null, said: "first" });
});

test("the folded generated file is skipped, and the open file with nothing before it starts the walk", () => {
  const c = contents();
  assert.equal(cardDiffMove(c, at("core/domain/d.lock"), { file: -1 }).to?.path, "core/domain/c.py", "from the folded file, back to what is shown before it");
  assert.equal(cardDiffMove(c, at("core/domain/d.lock"), { file: 1 }).said, "last");
  assert.equal(cardDiffMove(c, at(null), { file: 1 }).to?.path, "core/cli/a.py");
});

test("from a file the filter hides, the step restarts from its place among every file", () => {
  const c = contents("domain");
  assert.deepEqual(c.order.map((e) => e.change.path), ["core/domain/c.py"]);
  assert.equal(cardDiffMove(c, at("core/console/b.vue"), { file: 1 }).to?.path, "core/domain/c.py");
  assert.equal(cardDiffMove(c, at("core/console/b.vue"), { file: -1 }).said, "first");
});

test("nothing shown, nothing to go to and nothing said", () => {
  assert.deepEqual(cardDiffMove(contents("zzz"), at("core/cli/a.py"), { file: 1 }), { to: null, row: null, said: null });
});

test("the next unseen file comes after the open one in the order shown, and wraps to the start", () => {
  const a = "core/cli/a.py", b = "core/console/b.vue", c = "core/domain/c.py";
  assert.equal(cardDiffMove(contents("", [a]), at(a), { unseen: true }).to?.path, b);
  assert.equal(cardDiffMove(contents("", [b, c]), at(c), { unseen: true }).to?.path, a, "round to the start");
  assert.equal(cardDiffMove(contents("", [b]), at(a), { unseen: true }).to?.path, c, "a seen file is skipped");
});

test("an unseen file in a folded group is skipped, a filtered one too, and the open file is never its own next", () => {
  const lock = "core/domain/d.lock";
  const c = contents("", ["core/cli/a.py", "core/console/b.vue", "core/domain/c.py"]);
  assert.deepEqual(cardDiffMove(c, at("core/domain/c.py"), { unseen: true }), { to: null, row: null, said: "noneLeft" }, `${lock} is unseen but folded`);
  const f = contents("cli", ["core/console/b.vue", "core/domain/c.py", lock]);
  assert.equal(cardDiffMove(f, at("core/cli/a.py"), { unseen: true }).said, "noneLeft", "the one left is the open file itself");
  assert.equal(cardDiffMove(contents("cli", [lock]), at("core/cli/a.py"), { unseen: true }).said, "noneLeft", "the others are filtered away");
});

test("all seen says so: the open file stays, whatever the filter or the folds", () => {
  const all = FILES.map((f) => f.path);
  assert.deepEqual(cardDiffMove(contents("", all), at("core/domain/c.py"), { unseen: true }), { to: null, row: null, said: "allSeen" });
});

test("from a file the filter hides, the next unseen restarts from its place among every file", () => {
  const c = contents("domain", []);
  assert.equal(cardDiffMove(c, at("core/console/b.vue"), { unseen: true }).to?.path, "core/domain/c.py");
  assert.equal(cardDiffMove(contents("zzz"), at("core/cli/a.py"), { unseen: true }).said, null, "nothing shown, nothing said");
});

test("what is said is told in words", () => {
  const tongue = { language: "fr", t: (k: string) => k, label: (k: string) => k } as never;
  assert.equal(cardDiffSaidText("allSeen", tongue), "card.changes.said.allSeen");
  assert.equal(cardDiffSaidText("noneLeft", tongue), "card.changes.said.noneLeft");
  assert.equal(cardDiffSaidText("first", tongue), "card.changes.said.first");
  assert.equal(cardDiffSaidText("last", tongue), "card.changes.said.last");
});

// Hunks: a.py has three (rows 0, 3 and 6), b.vue two (rows 0 and 2), c.py none.
const hunk = (text = "@@") => ({ kind: "hunk" as const, old: null, new: null, text });
const ctx = (n: number) => ({ kind: "ctx" as const, old: n, new: n, text: "x" });
const WITH_HUNKS = [
  { ...file("core/cli/a.py"), rows: [hunk(), ctx(1), ctx(2), hunk(), ctx(5), ctx(6), hunk(), ctx(9)] },
  { ...file("core/console/b.vue"), rows: [hunk(), ctx(1), hunk(), ctx(4)] },
  file("core/domain/c.py"),
  file("core/domain/d.lock", "generated"),
];
const hunks = cardDiffContents(WITH_HUNKS, [{ repository: "app" } as CardDiffSource], { by: "module", filter: "", toggled: new Set(), queue: [], seen: () => false });
const here = (hunk: number, more: { past?: boolean; end?: boolean } = {}) => ({ hunk, past: false, end: false, ...more });
const go = (path: string, h: ReturnType<typeof here>, move: 1 | -1) => {
  const a = cardDiffMove(hunks, { open: WITH_HUNKS.find((f) => f.path === path) ?? null, here: h }, { hunk: move });
  return { to: a.to?.path ?? null, row: a.row, said: a.said };
};

test("J brings the next hunk of the file, and the next file's first one from the last hunk or the end of the file", () => {
  assert.deepEqual(go("core/cli/a.py", here(0), 1), { to: "core/cli/a.py", row: 3, said: null });
  assert.deepEqual(go("core/cli/a.py", here(1), 1), { to: "core/cli/a.py", row: 6, said: null });
  assert.deepEqual(go("core/cli/a.py", here(2), 1), { to: "core/console/b.vue", row: 0, said: null }, "the last hunk");
  assert.deepEqual(go("core/cli/a.py", here(0, { end: true }), 1), { to: "core/console/b.vue", row: 0, said: null }, "the end of the file is on screen");
  assert.deepEqual(go("core/console/b.vue", here(1), 1), { to: "core/domain/c.py", row: null, said: null }, "a file with no hunk opens at its top");
});

test("K brings the head of the hunk it is in once past it, else the previous hunk, else the previous file's last one", () => {
  assert.deepEqual(go("core/cli/a.py", here(1, { past: true }), -1), { to: "core/cli/a.py", row: 3, said: null });
  assert.deepEqual(go("core/cli/a.py", here(1), -1), { to: "core/cli/a.py", row: 0, said: null });
  assert.deepEqual(go("core/console/b.vue", here(0), -1), { to: "core/cli/a.py", row: 6, said: null });
  assert.deepEqual(go("core/domain/c.py", here(0), -1), { to: "core/console/b.vue", row: 2, said: null }, "a file with no hunk goes back to the one before it");
  assert.deepEqual(go("core/console/b.vue", here(0, { past: true }), -1), { to: "core/console/b.vue", row: 0, said: null }, "past the first hunk: its own head first");
});

test("at the ends of the order shown they say so and stay", () => {
  assert.deepEqual(go("core/domain/c.py", here(0), 1), { to: null, row: null, said: "lastHunk" }, "the generated file is folded, so c.py is the last");
  assert.deepEqual(go("core/cli/a.py", here(0), -1), { to: null, row: null, said: "firstHunk" });
  assert.deepEqual(go("core/cli/a.py", here(2, { end: true }), 1).said, null);
  assert.equal(cardDiffMove(contents("zzz"), at("core/cli/a.py"), { hunk: 1 }).said, null, "nothing shown, nothing said");
});

test("the hunk moves are told in words", () => {
  const tongue = { language: "fr", t: (k: string) => k, label: (k: string) => k } as never;
  assert.equal(cardDiffSaidText("lastHunk", tongue), "card.changes.said.lastHunk");
  assert.equal(cardDiffSaidText("firstHunk", tongue), "card.changes.said.firstHunk");
});
