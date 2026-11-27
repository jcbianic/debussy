import { test } from "node:test";
import assert from "node:assert/strict";
import { ref } from "vue";
import { mountComposable, startEach } from "../../../../test/composable.ts";
import { CHANGES, SOURCE } from "../../test/fixtures.ts";
import { cardDiffSeenStore, cardDiffSeenWith } from "../utils/cardDiffSeen.ts";
import { CARD_DIFF_BY_STORE, useCardDiffReading } from "./useCardDiffReading.ts";

startEach(import.meta.url);

const FILES = CHANGES.map((c) => ({ ...c, nature: c.path.endsWith(".md") ? "docs" : "source" }) as typeof CHANGES[number]);
const reading = (card = () => "42", files = FILES) => mountComposable(() => useCardDiffReading(card, ref(files), ref([SOURCE]), ref([])));
const store = () => globalThis.localStorage;

test("the grouping is module by default, kept from one mount to the next, and an unknown value is module", async () => {
  store().removeItem(CARD_DIFF_BY_STORE);
  const first = await reading();
  assert.equal(first.result.by.value, "module");
  first.result.act({ by: "nature" });
  assert.equal(store().getItem(CARD_DIFF_BY_STORE), "nature");
  await first.unmount();
  const second = await reading();
  assert.equal(second.result.by.value, "nature");
  await second.unmount();
  store().setItem(CARD_DIFF_BY_STORE, "commit");
  const third = await reading();
  assert.equal(third.result.by.value, "module");
  await third.unmount();
  store().removeItem(CARD_DIFF_BY_STORE);
});

test("the grouping holds from a card to the next", async () => {
  const id = ref("42");
  const { result, unmount } = await reading(() => id.value);
  result.act({ by: "folder" });
  id.value = "43";
  await Promise.resolve();
  assert.equal(result.by.value, "folder");
  await unmount();
  store().removeItem(CARD_DIFF_BY_STORE);
});

test("the Diff opens on the first file of the order shown, and the open file stays open under a filter that hides it", async () => {
  const { result, unmount } = await reading(() => "42", [FILES[1]!, FILES[0]!]);
  assert.equal(result.selected.value?.path, "core/tri.py", "the module core comes before the root");
  result.select("notes.md");
  result.act({ filter: "tri" });
  assert.equal(result.selected.value?.path, "notes.md");
  assert.deepEqual(result.contents.value.order.map((e) => e.change.path), ["core/tri.py"]);
  result.act({ move: { file: -1 } });
  assert.equal(result.selected.value?.path, "core/tri.py", "from the hidden file the step reaches the next one shown");
  await unmount();
});

test("a fold turns a group over, and another card forgets them", async () => {
  const id = ref("42");
  const { result, unmount } = await reading(() => id.value);
  const fold = result.contents.value.sections[0]!.groups[0]!.fold;
  result.act({ fold });
  assert.equal(result.contents.value.sections[0]!.groups[0]!.folded, true);
  id.value = "43";
  await Promise.resolve();
  assert.equal(result.contents.value.sections[0]!.groups[0]!.folded, false);
  await unmount();
});

const seenOf = (r: { contents: { value: { every: readonly { change: { path: string }; seen: boolean }[] } } }) => r.contents.value.every.filter((e) => e.seen).map((e) => e.change.path);

test("v marks the open file and goes to the next unseen; v on a seen file unmarks it and stays", async () => {
  store().removeItem(cardDiffSeenStore("42"));
  const { result, unmount } = await reading();
  assert.equal(result.selected.value?.path, "core/tri.py");
  assert.equal(result.act({ move: { unseen: true } }), null);
  assert.deepEqual(seenOf(result), ["core/tri.py"]);
  assert.equal(result.selected.value?.path, "notes.md");
  result.act({ seen: "core/tri.py", on: false });
  assert.deepEqual(seenOf(result), []);
  result.act({ seen: "notes.md", on: true });
  result.select("notes.md");
  result.act({ move: { unseen: true } });
  assert.deepEqual(seenOf(result), [], "a seen file taken again is unseen, and the walk stays on it");
  assert.equal(result.selected.value?.path, "notes.md");
  await unmount();
  store().removeItem(cardDiffSeenStore("42"));
});

test("a click on a mark changes no file; the last unseen marked stays open and says all is seen", async () => {
  store().removeItem(cardDiffSeenStore("42"));
  const { result, unmount } = await reading();
  result.act({ seen: "notes.md", on: true });
  assert.equal(result.selected.value?.path, "core/tri.py", "the open file did not change");
  assert.equal(result.act({ move: { unseen: true } }), "allSeen");
  assert.equal(result.selected.value?.path, "core/tri.py");
  await unmount();
  store().removeItem(cardDiffSeenStore("42"));
});

test("with an unseen file left away from the order shown, the last one says none is left in it", async () => {
  store().removeItem(cardDiffSeenStore("42"));
  const { result, unmount } = await reading();
  result.act({ filter: "tri" });
  assert.equal(result.act({ move: { unseen: true } }), "noneLeft");
  await unmount();
  store().removeItem(cardDiffSeenStore("42"));
});

test("what is seen holds across a reload, one card's apart from another's, and is the same under any grouping", async () => {
  store().removeItem(cardDiffSeenStore("42"));
  store().removeItem(cardDiffSeenStore("43"));
  const first = await reading();
  first.result.act({ seen: "notes.md", on: true });
  await Promise.resolve();
  assert.deepEqual(Object.keys(JSON.parse(store().getItem(cardDiffSeenStore("42"))!)), ["notes.md"]);
  await first.unmount();
  const second = await reading();
  assert.deepEqual(seenOf(second.result), ["notes.md"]);
  second.result.act({ by: "folder" });
  assert.deepEqual(seenOf(second.result), ["notes.md"]);
  await second.unmount();
  const other = await reading(() => "43");
  assert.deepEqual(seenOf(other.result), []);
  await other.unmount();
  store().removeItem(cardDiffSeenStore("42"));
  store().removeItem(CARD_DIFF_BY_STORE);
});

test("another card is read with its own seen files; an unreadable store is nothing seen", async () => {
  store().setItem(cardDiffSeenStore("43"), "{broken");
  store().setItem(cardDiffSeenStore("42"), JSON.stringify(cardDiffSeenWith({}, FILES[1]!, true)));
  const id = ref("42");
  const { result, unmount } = await reading(() => id.value);
  assert.deepEqual(seenOf(result), ["notes.md"]);
  id.value = "43";
  await Promise.resolve();
  assert.deepEqual(seenOf(result), []);
  await unmount();
  store().removeItem(cardDiffSeenStore("42"));
  store().removeItem(cardDiffSeenStore("43"));
});

test("a new read of the diff leaves seen only the files that did not change", async () => {
  store().removeItem(cardDiffSeenStore("42"));
  const files = ref(FILES.map((f) => ({ ...f })));
  const { result, unmount } = await mountComposable(() => useCardDiffReading(() => "42", files, ref([SOURCE]), ref([])));
  result.act({ seen: "core/tri.py", on: true });
  result.act({ seen: "notes.md", on: true });
  files.value = files.value.map((f) => (f.path === "notes.md" ? { ...f, rows: [...f.rows, { kind: "add", old: null, new: 3, text: "trois" } as never] } : { ...f, rows: [...f.rows] }));
  assert.deepEqual(seenOf(result), ["core/tri.py"]);
  await unmount();
  store().removeItem(cardDiffSeenStore("42"));
});

// tri.py with a second hunk (rows 0 and 4), notes.md with one.
const TWO = [{ ...FILES[0]!, rows: [...FILES[0]!.rows, { kind: "hunk", old: null, new: null, text: "@@ -20,1 +20,1 @@" } as never, { kind: "ctx", old: 20, new: 20, text: "x" } as never] }, FILES[1]!];
const hunks = () => mountComposable(() => useCardDiffReading(() => "42", ref(TWO), ref([SOURCE]), ref([])));
const here = (hunk: number, more: { past?: boolean; end?: boolean } = {}) => ({ hunk, past: false, end: false, ...more });

test("J and K set the open file and say which row to bring under its head, a new sequence number each time", async () => {
  const { result, unmount } = await hunks();
  assert.equal(result.focus.value, null, "nothing to bring before the reader moves");
  result.act({ here: here(0) });
  assert.equal(result.act({ move: { hunk: 1 } }), null);
  assert.deepEqual(result.focus.value, { path: "core/tri.py", row: 4, seq: 1, flash: null });
  assert.equal(result.selected.value?.path, "core/tri.py");
  result.act({ here: here(1) });
  result.act({ move: { hunk: 1 } });
  assert.deepEqual(result.focus.value, { path: "notes.md", row: 0, seq: 2, flash: null }, "from the last hunk: the next file's first");
  assert.equal(result.selected.value?.path, "notes.md");
  result.act({ move: { hunk: -1 } });
  assert.deepEqual(result.focus.value, { path: "core/tri.py", row: 4, seq: 3, flash: null }, "the reading restarts from the top of the file it arrives in, so K reaches the previous file's last hunk");
  await unmount();
});

test("at the ends J and K say so and move nothing", async () => {
  const { result, unmount } = await hunks();
  result.select("notes.md");
  result.act({ here: here(0) });
  assert.equal(result.act({ move: { hunk: 1 } }), "lastHunk");
  assert.equal(result.selected.value?.path, "notes.md");
  result.select("core/tri.py");
  result.act({ here: here(0) });
  assert.equal(result.act({ move: { hunk: -1 } }), "firstHunk");
  await unmount();
});

test("a file step or a choice brings the file to its top, and K from the head of a hunk past it brings that head", async () => {
  const { result, unmount } = await hunks();
  result.act({ move: { file: 1 } });
  assert.deepEqual(result.focus.value, { path: "notes.md", row: null, seq: 1, flash: null });
  result.select("core/tri.py");
  assert.deepEqual(result.focus.value, { path: "core/tri.py", row: null, seq: 2, flash: null });
  result.act({ here: here(1, { past: true }) });
  result.act({ move: { hunk: -1 } });
  assert.deepEqual(result.focus.value, { path: "core/tri.py", row: 4, seq: 3, flash: null });
  await unmount();
});

// Comments: tri.py has a sent one on line 5, notes.md a queued one on line 2, and the lock file (folded, generated) a queued one on line 1.
const LOCK = { ...FILES[0]!, path: "uv.lock", nature: "generated", rows: [{ kind: "hunk", old: null, new: null, text: "@@" } as never, { kind: "add", old: null, new: 1, text: "x" } as never] } as typeof FILES[number];
const SENT = { line: 5, end_line: null, side: "new", text: "s", at: "", actor: "d", actor_name: "D", anchor: "", outdated: false } as never;
const NOTED = [{ ...FILES[0]!, comments: [SENT] }, FILES[1]!, LOCK];
const QUEUE = [{ path: "notes.md", line: 2, side: "new" as const, text: "q" }, { path: "uv.lock", line: 1, side: "new" as const, text: "l" }, { path: "gone.py", line: 1, side: "new" as const, text: "g" }];
const noted = () => mountComposable(() => useCardDiffReading(() => "42", ref(NOTED), ref([SOURCE]), ref(QUEUE)));

test("a click on the queue opens the file at the comment's line, lights it, and unfolds the group the file is folded in", async () => {
  const { result, unmount } = await noted();
  const lock = () => result.contents.value.sections[0]!.groups.at(-1)!;
  assert.equal(lock().folded, true);
  assert.equal(result.act({ move: { queued: 1 } }), null);
  assert.equal(result.selected.value?.path, "uv.lock");
  assert.equal(lock().folded, false, "the group opens");
  assert.deepEqual(result.focus.value, { path: "uv.lock", row: 1, seq: 1, flash: { line: 1, end_line: 1, side: "new" } });
  result.act({ filter: "notes" });
  result.act({ move: { queued: 0 } });
  assert.equal(result.selected.value?.path, "notes.md");
  assert.equal(result.filter.value, "notes", "the filter stays");
  assert.equal(result.focus.value?.seq, 2);
  await unmount();
});

test("a queued comment of a file out of the diff goes nowhere", async () => {
  const { result, unmount } = await noted();
  const before = result.selected.value;
  assert.equal(result.act({ move: { queued: 2 } }), null);
  assert.equal(result.selected.value, before);
  assert.equal(result.focus.value, null);
  await unmount();
});

test("m goes from comment to comment, starting from the last one reached, says k/n, and unfolds a group", async () => {
  const { result, unmount } = await noted();
  assert.deepEqual(result.act({ move: { note: 1 } }), { note: 1, of: 3 });
  assert.equal(result.selected.value?.path, "core/tri.py");
  assert.deepEqual(result.focus.value, { path: "core/tri.py", row: 3, seq: 1, flash: { line: 5, end_line: 5, side: "new" } });
  assert.deepEqual(result.act({ move: { note: 1 } }), { note: 2, of: 3 });
  assert.equal(result.selected.value?.path, "notes.md");
  assert.deepEqual(result.act({ move: { note: 1 } }), { note: 3, of: 3 });
  assert.equal(result.selected.value?.path, "uv.lock");
  assert.equal(result.contents.value.sections[0]!.groups.at(-1)!.folded, false);
  assert.deepEqual(result.act({ move: { note: -1 } }), { note: 2, of: 3 }, "M goes back");
  assert.equal(result.selected.value?.path, "notes.md");
  await unmount();
});

test("moving by file, by hunk or by choice forgets the last comment reached", async () => {
  const { result, unmount } = await noted();
  result.act({ move: { note: 1 } });
  result.act({ move: { note: 1 } });
  result.select("core/tri.py");
  result.act({ here: { hunk: 0, past: false, end: false } });
  assert.deepEqual(result.act({ move: { note: 1 } }), { note: 1, of: 3 }, "from the hunk being read: the first comment after it");
  await unmount();
});

test("no comment says so", async () => {
  const { result, unmount } = await reading();
  assert.equal(result.act({ move: { note: 1 } }), "noNote");
  await unmount();
});
