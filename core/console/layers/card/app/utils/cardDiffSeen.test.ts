import { test } from "node:test";
import assert from "node:assert/strict";
import { cardDiffIsSeen, cardDiffSeenAll, cardDiffSeenCount, cardDiffSeenRead, cardDiffSeenStore, cardDiffSeenWith } from "./cardDiffSeen.ts";
import type { CardChange } from "./cards.ts";

const file = (more: Partial<CardChange> = {}): CardChange => ({
  path: "core/a.py", nature: "source", kind: "edit", added: 2, removed: 1, truncated: false, comments: [], repository: "app", pull: 0,
  rows: [{ kind: "add", old: null, new: 1, text: "x" }, { kind: "del", old: 1, new: null, text: "y" }] as CardChange["rows"], ...more,
});

test("a file marked is seen, and unmarked is not, with nothing else touched", () => {
  const a = file(), b = file({ path: "core/b.py" });
  const on = cardDiffSeenWith({}, a, true);
  assert.equal(cardDiffIsSeen(on, a), true);
  assert.equal(cardDiffIsSeen(on, b), false);
  assert.equal(cardDiffIsSeen(cardDiffSeenWith(on, a, false), a), false);
});

test("the seen state is the file's lines and counts: the same lines in another object stay seen, a change of any makes it unseen", () => {
  const a = file();
  const on = cardDiffSeenWith({}, a, true);
  assert.equal(cardDiffIsSeen(on, file({ rows: [...a.rows] })), true);
  assert.equal(cardDiffIsSeen(on, file({ rows: [{ ...a.rows[0]!, text: "z" }, a.rows[1]!] })), false, "a line changed");
  assert.equal(cardDiffIsSeen(on, file({ rows: [{ ...a.rows[0]!, kind: "ctx" } as never, a.rows[1]!] })), false, "a line's type changed");
});

test("a file cut short that changes beyond the cut becomes unseen: only its counts moved", () => {
  const cut = file({ truncated: true });
  const on = cardDiffSeenWith({}, cut, true);
  assert.equal(cardDiffIsSeen(on, file({ truncated: true, added: 40 })), false);
  assert.equal(cardDiffIsSeen(on, file({ truncated: true, removed: 9 })), false);
  assert.equal(cardDiffIsSeen(on, file({ truncated: false })), false);
  assert.equal(cardDiffIsSeen(on, file({ truncated: true })), true);
});

test("the store reads back what was written, per card", () => {
  const on = cardDiffSeenWith({}, file(), true);
  assert.deepEqual(cardDiffSeenRead(JSON.stringify(on)), on);
  assert.notEqual(cardDiffSeenStore("1"), cardDiffSeenStore("2"));
});

test("an unreadable store is nothing seen, and a value that is not a string is dropped", () => {
  assert.deepEqual(cardDiffSeenRead(null), {});
  assert.deepEqual(cardDiffSeenRead("{not json"), {});
  assert.deepEqual(cardDiffSeenRead("[1]"), {});
  assert.deepEqual(cardDiffSeenRead('"x"'), {});
  assert.deepEqual(cardDiffSeenRead('{"a":"h","b":3,"c":null}'), { a: "h" });
});

test("332:C7 everything is seen when every file is, with nothing to look at there is no tick, and a file seen as it no longer is does not count", () => {
  const a = file(), b = file({ path: "core/b.py" });
  assert.equal(cardDiffSeenAll([], {}), false, "no file, no tick");
  assert.equal(cardDiffSeenAll([a, b], cardDiffSeenWith({}, a, true)), false);
  const both = cardDiffSeenWith(cardDiffSeenWith({}, a, true), b, true);
  assert.equal(cardDiffSeenAll([a, b], both), true);
  assert.equal(cardDiffSeenCount([a, b], cardDiffSeenWith({}, a, true)), 1);
  assert.equal(cardDiffSeenAll([a, file({ path: "core/b.py", added: 9 })], both), false, "seen with an older fingerprint");
  assert.equal(cardDiffSeenAll([a], both), true, "a path seen that is no longer in the diff is ignored");
  assert.equal(cardDiffSeenCount([a], both), 1);
});

test("a file seen on one pull request is not seen on another, and the other way round (card 319)", () => {
  const on0 = file(), on7 = file({ pull: 7 });
  const seen0 = cardDiffSeenWith({}, on0, true);
  assert.equal(cardDiffIsSeen(seen0, on0), true);
  assert.equal(cardDiffIsSeen(seen0, on7), false, "same path, same lines: not seen on the pull 7");
  const seen7 = cardDiffSeenWith({}, on7, true);
  assert.equal(cardDiffIsSeen(seen7, on7), true);
  assert.equal(cardDiffIsSeen(seen7, on0), false);
  assert.equal(cardDiffIsSeen(cardDiffSeenWith(seen7, on7, false), on7), false, "unmarking it touches the pull 7's mark only");
  assert.equal(cardDiffIsSeen(cardDiffSeenWith(seen0, on7, true), on0), true, "marking on the pull 7 leaves the default read's mark");
});

test("the key of a file read by default stays its path: the marks kept before card 319 are still seen", () => {
  assert.deepEqual(Object.keys(cardDiffSeenWith({}, file(), true)), ["core/a.py"]);
  assert.deepEqual(Object.keys(cardDiffSeenWith({}, file({ pull: 7 }), true)), ["7|core/a.py"]);
});
