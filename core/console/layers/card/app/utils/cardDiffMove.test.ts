import { test } from "node:test";
import assert from "node:assert/strict";
import { cardDiffMove, cardDiffSaidText } from "./cardDiffMove.ts";
import { cardDiffContents } from "./cardDiffContents.ts";
import type { CardChange, CardDiffSource } from "./cards.ts";

const file = (path: string, nature: CardChange["nature"] = "source"): CardChange => ({ path, nature, kind: "edit", added: 1, removed: 0, rows: [], truncated: false, comments: [], repository: "app", pull: 0 });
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

// Comments: a.py (rows: hunk 0, ctx 1·2, hunk 3, ctx 5·6, hunk 6, ctx 9) has a sent comment on line 2, one on lines 5–6, one outdated, one on 2–5 that is no longer whole;
// b.vue has a sent one on line 4; the queue has one on a.py line 2 (the same line as the sent one), one on b.vue line 1, one on a lost range of a.py, one on a file not in the diff.
const sent = (line: number, more: Partial<CardChange["comments"][number]> = {}) => ({ line, end_line: null, side: "new", text: `s${line}`, at: "", actor: "d", actor_name: "D", anchor: "", outdated: false, ...more }) as CardChange["comments"][number];
const NOTED = [
  { ...WITH_HUNKS[0]!, comments: [sent(2), sent(5, { end_line: 6 }), sent(1, { outdated: true }), sent(2, { end_line: 5 })] },
  { ...WITH_HUNKS[1]!, comments: [sent(4)] },
  WITH_HUNKS[2]!, WITH_HUNKS[3]!,
];
const q = (path: string, line: number, end_line?: number) => ({ path, line, ...(end_line ? { end_line } : {}), side: "new" as const, text: `q${line}` });
const QUEUE = [q("core/cli/a.py", 2), q("core/console/b.vue", 1), q("core/cli/a.py", 1, 9), q("gone.py", 3)];
const noted = (filter = "", toggled: string[] = []) => cardDiffContents(NOTED, [{ repository: "app" } as CardDiffSource], { by: "module", filter, toggled: new Set(toggled), queue: QUEUE, seen: () => false });
const jump = (path: string | null, move: Parameters<typeof cardDiffMove>[2], place: Partial<Parameters<typeof cardDiffMove>[1]> = {}, c = noted()) => {
  const a = cardDiffMove(c, { open: NOTED.find((f) => f.path === path) ?? null, ...place }, move);
  return { to: a.to?.path ?? null, row: a.row, said: a.said, flash: a.flash ?? null };
};
const flash = (line: number, end_line = line) => ({ line, end_line, side: "new" });

test("m walks the current sent comments and the queued whole ones, file after file, then by row, and says k/n", () => {
  assert.deepEqual(jump("core/cli/a.py", { note: 1 }, { here: here(0) }), { to: "core/cli/a.py", row: 2, said: { note: 1, of: 5 }, flash: flash(2) }, "from the first hunk: the first comment of the file");
  const at = (row: number, path = "core/cli/a.py", k?: number) => ({ note: { path, row, ...(k ? { k } : {}) } });
  assert.deepEqual(jump("core/cli/a.py", { note: 1 }, at(2, "core/cli/a.py", 1)), { to: "core/cli/a.py", row: 2, said: { note: 2, of: 5 }, flash: flash(2) }, "a queued comment on the line of a sent one comes after it");
  assert.deepEqual(jump("core/cli/a.py", { note: 1 }, at(4, "core/cli/a.py", 3)), { to: "core/console/b.vue", row: 1, said: { note: 4, of: 5 }, flash: flash(1) }, "from file to file");
  assert.deepEqual(jump("core/console/b.vue", { note: 1 }, at(3, "core/console/b.vue", 5)), { to: "core/cli/a.py", row: 2, said: { note: 1, of: 5 }, flash: flash(2) }, "round to the start");
});

test("M goes back, rounds to the end, and starts from the current hunk when no comment was reached", () => {
  const at = (row: number, path = "core/cli/a.py", k?: number) => ({ note: { path, row, ...(k ? { k } : {}) } });
  assert.deepEqual(jump("core/console/b.vue", { note: -1 }, at(1, "core/console/b.vue")), { to: "core/cli/a.py", row: 4, said: { note: 3, of: 5 }, flash: flash(5, 6) });
  assert.deepEqual(jump("core/cli/a.py", { note: -1 }, at(2)), { to: "core/console/b.vue", row: 3, said: { note: 5, of: 5 }, flash: flash(4) }, "round to the end");
  assert.deepEqual(jump("core/cli/a.py", { note: 1 }, { here: here(1) }), { to: "core/cli/a.py", row: 4, said: { note: 3, of: 5 }, flash: flash(5, 6) }, "from the second hunk (row 3)");
  assert.deepEqual(jump("core/cli/a.py", { note: -1 }, { here: here(1) }).said, { note: 2, of: 5 }, "before the second hunk: the queued comment on line 2");
});

test("an outdated comment, one on a range no longer whole and a queued one of a lost range are never visited", () => {
  const visited = new Set<string>();
  let place: { note: { path: string; row: number } } | undefined;
  for (let i = 0; i < 5; i++) {
    const a = cardDiffMove(noted(), { open: NOTED[0]!, ...(place ?? { here: here(0) }) }, { note: 1 });
    visited.add(`${a.to!.path}:${a.row}`);
    place = { note: { path: a.to!.path, row: a.row! } };
  }
  assert.deepEqual([...visited].sort(), ["core/cli/a.py:2", "core/cli/a.py:4", "core/console/b.vue:1", "core/console/b.vue:3"]);
});

test("no comment to visit says so and stays", () => {
  const none = cardDiffContents(FILES, [{ repository: "app" } as CardDiffSource], { by: "module", filter: "", toggled: new Set(), queue: [], seen: () => false });
  assert.deepEqual(cardDiffMove(none, at("core/cli/a.py"), { note: 1 }), { to: null, row: null, said: "noNote" });
  assert.deepEqual(cardDiffMove(none, at("core/cli/a.py"), { note: -1 }), { to: null, row: null, said: "noNote" });
});

test("a comment of a file the filter hides or a group folds away is reached all the same", () => {
  const at = { note: { path: "core/cli/a.py", row: 4 } };
  assert.equal(jump("core/cli/a.py", { note: 1 }, at, noted("b.vue")).to, "core/console/b.vue");
  const fold = noted().sections[0]!.groups.find((g) => g.name === "console")!.fold;
  assert.equal(noted("", [fold]).sections[0]!.groups.find((g) => g.name === "console")!.folded, true);
  assert.equal(jump("core/cli/a.py", { note: 1 }, at, noted("", [fold])).to, "core/console/b.vue");
});

test("a click on the queue's entry opens its file, at the line it was made on, whatever the filter or the folds", () => {
  assert.deepEqual(jump("core/console/b.vue", { queued: 0 }), { to: "core/cli/a.py", row: 2, said: null, flash: flash(2) });
  assert.deepEqual(jump("core/cli/a.py", { queued: 1 }, {}, noted("cli")), { to: "core/console/b.vue", row: 1, said: null, flash: flash(1) }, "the filter hides the file: it opens all the same");
});

test("a queued range that is no longer whole opens its file at the top, and a file out of the diff opens nothing", () => {
  assert.deepEqual(jump("core/console/b.vue", { queued: 2 }), { to: "core/cli/a.py", row: null, said: null, flash: null });
  assert.deepEqual(jump("core/console/b.vue", { queued: 3 }), { to: null, row: null, said: null, flash: null });
  assert.deepEqual(jump("core/console/b.vue", { queued: 9 }), { to: null, row: null, said: null, flash: null }, "no such entry");
});

test("332:C1 a click on the queue's entry for a whole file opens that file at its top, with nothing to light", () => {
  const c = cardDiffContents(NOTED, [{ repository: "app" } as CardDiffSource], { by: "module", filter: "", toggled: new Set(), queue: [q("core/cli/a.py", 0)], seen: () => false });
  assert.deepEqual(jump("core/console/b.vue", { queued: 0 }, {}, c), { to: "core/cli/a.py", row: null, said: null, flash: null });
});

test("the comment moves are told in words", () => {
  const tongue = { language: "fr", t: (k: string) => k, label: (k: string, p?: { note: number; of: number }) => (p ? `${k}:${p.note}/${p.of}` : k) } as never;
  assert.equal(cardDiffSaidText("noNote", tongue), "card.changes.said.noNote");
  assert.equal(cardDiffSaidText({ note: 2, of: 5 }, tongue), "card.changes.said.note:2/5");
});
