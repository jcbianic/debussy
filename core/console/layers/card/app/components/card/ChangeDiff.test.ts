import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { CardChange, CardDiffComment } from "../../utils/cards.ts";
import ChangeDiff from "./ChangeDiff.vue";

const row = (kind: "hunk" | "add" | "del" | "ctx", old: number | null, nw: number | null, text = `l${old ?? ""}${nw ?? ""}`) => ({ kind, old, new: nw, text });
// rows: 0 hunk, 1 ctx 4, 2 del 5, 3 add 5, 4 add 6, 5 add 7, 6 ctx 8/9, 7 add 11 (the line 10 is not in the diff)
const FILE: CardChange = { path: "core/tri.py", nature: "source", kind: "edit", added: 4, removed: 1, truncated: false, comments: [], repository: "app", pull: 0, rows: [
  row("hunk", null, null, "@@ -4,5 +4,8 @@"), row("ctx", 4, 4), row("del", 5, null), row("add", null, 5), row("add", null, 6), row("add", null, 7), row("ctx", 8, 9), row("add", null, 11),
] };
// row i is line i (1 to 20), so that a row's index says its line
const BIG: CardChange = { ...FILE, rows: [row("hunk", null, null, "@@ -1,20 +1,20 @@"), ...Array.from({ length: 20 }, (_, i) => row("ctx", i + 1, i + 1))] };
const sent = (more: Partial<CardDiffComment> = {}): CardDiffComment => ({ text: "Pourquoi ?", at: "2026-11-09T10:00:00Z", actor: "director", actor_name: "director", line: 5, end_line: 7, side: "new", anchor: "l5\nl6\nl7", outdated: false, ...more });
const tick = () => new Promise((r) => setTimeout(r, 0));
const rowsOf = (findAll: (s: string) => Element[]) => findAll("[data-test=card-row]");
const plus = (findAll: (s: string) => Element[], i: number) => rowsOf(findAll)[i]!.querySelector("[data-test=card-comment-add]") as HTMLElement;
const click = async (el: Element, shiftKey = false) => { el.dispatchEvent(new MouseEvent("click", { bubbles: true, shiftKey, cancelable: true })); await tick(); };
const pointer = async (el: Element, type: string, init: MouseEventInit = {}) => {
  const e = new MouseEvent(type, { bubbles: type !== "pointerleave", cancelable: true, button: 0, ...init });
  el.dispatchEvent(e);
  await tick();
  return e;
};
const marked = (findAll: (s: string) => Element[]) => rowsOf(findAll).flatMap((r, i) => (r.hasAttribute("data-range") ? [i] : []));
const composerAfter = (findAll: (s: string) => Element[]) => rowsOf(findAll).findIndex((r) => r.nextElementSibling?.querySelector("[data-test=card-composer]"));
const type = async (find: (s: string) => Element | null, text: string) => {
  const field = find("[data-test=card-composer] textarea") as HTMLTextAreaElement;
  field.value = text;
  field.dispatchEvent(new Event("input"));
  await tick();
  find("[data-test=card-composer]")!.dispatchEvent(new Event("submit", { cancelable: true }));
  await tick();
};

test("a click on a « + » then a shift-click on another of the same side marks the range and opens the field under its last line", async () => {
  const { find, findAll, emitted, unmount } = await mount(ChangeDiff, { file: FILE });
  await click(plus(findAll, 3));
  assert.deepEqual(marked(findAll), [3]);
  await click(plus(findAll, 5), true);
  assert.deepEqual(marked(findAll), [3, 4, 5]);
  assert.equal(composerAfter(findAll), 5);
  await type(find, "Et le reste ?");
  assert.deepEqual(emitted.comment, [[{ path: "core/tri.py", line: 5, end_line: 7, side: "new", text: "Et le reste ?" }]]);
  assert.deepEqual(marked(findAll), [], "the field closes once queued");
  unmount();
});

test("a range upwards is the same range", async () => {
  const { find, findAll, emitted, unmount } = await mount(ChangeDiff, { file: FILE });
  await click(plus(findAll, 5));
  await click(plus(findAll, 3), true);
  assert.deepEqual(marked(findAll), [3, 4, 5]);
  await type(find, "Haut");
  assert.deepEqual(emitted.comment, [[{ path: "core/tri.py", line: 5, end_line: 7, side: "new", text: "Haut" }]]);
  unmount();
});

test("a single line is emitted with no end_line", async () => {
  const { find, findAll, emitted, unmount } = await mount(ChangeDiff, { file: FILE });
  await click(plus(findAll, 4));
  await type(find, "Une");
  assert.deepEqual(emitted.comment, [[{ path: "core/tri.py", line: 6, side: "new", text: "Une" }]]);
  unmount();
});

test("a shift-click that cannot make a range (other side, a hole) is a plain click", async () => {
  const { findAll, unmount } = await mount(ChangeDiff, { file: FILE });
  await click(plus(findAll, 3));
  await click(plus(findAll, 2), true);
  assert.deepEqual(marked(findAll), [2], "the field moved to that line alone");
  await click(plus(findAll, 6), true);
  assert.deepEqual(marked(findAll), [6]);
  await click(plus(findAll, 7), true);
  assert.deepEqual(marked(findAll), [7]);
  unmount();
});

test("a shift-click with no « + » clicked before is a plain click", async () => {
  const { findAll, unmount } = await mount(ChangeDiff, { file: FILE });
  await click(plus(findAll, 4), true);
  assert.deepEqual(marked(findAll), [4]);
  unmount();
});

test("dragging from a « + » over the rows marks the range as it goes and opens the field at the release", async () => {
  const { find, findAll, emitted, unmount } = await mount(ChangeDiff, { file: FILE });
  const down = await pointer(plus(findAll, 3), "pointerdown");
  assert.equal(down.defaultPrevented, true, "no text selection starts from a « + »");
  assert.ok(find("[data-test=card-diff] .diff")!.hasAttribute("data-dragging"));
  await pointer(rowsOf(findAll)[4]!.querySelector("code")!, "pointerover");
  await pointer(rowsOf(findAll)[5]!.querySelector(".diff__n")!, "pointerover");
  assert.deepEqual(marked(findAll), [3, 4, 5]);
  assert.equal(composerAfter(findAll), -1, "no field while the pointer is down");
  await pointer(rowsOf(findAll)[5]!.querySelector("code")!, "pointerup");
  assert.ok(!find(".diff")!.hasAttribute("data-dragging"));
  assert.equal(composerAfter(findAll), 5);
  await type(find, "Glissé");
  assert.deepEqual(emitted.comment, [[{ path: "core/tri.py", line: 5, end_line: 7, side: "new", text: "Glissé" }]]);
  unmount();
});

test("dragging upwards makes the same range", async () => {
  const { findAll, unmount } = await mount(ChangeDiff, { file: FILE });
  await pointer(plus(findAll, 5), "pointerdown");
  await pointer(rowsOf(findAll)[3]!, "pointerover");
  await pointer(rowsOf(findAll)[3]!, "pointerup");
  assert.deepEqual(marked(findAll), [3, 4, 5]);
  unmount();
});

test("a drag that crosses a removed line or a hole keeps its last valid range", async () => {
  const { findAll, unmount } = await mount(ChangeDiff, { file: FILE });
  await pointer(plus(findAll, 3), "pointerdown");
  await pointer(rowsOf(findAll)[4]!, "pointerover");
  await pointer(rowsOf(findAll)[2]!, "pointerover");
  assert.deepEqual(marked(findAll), [3, 4]);
  await pointer(rowsOf(findAll)[7]!, "pointerover");
  assert.deepEqual(marked(findAll), [3, 4]);
  await pointer(rowsOf(findAll)[5]!, "pointerover");
  assert.deepEqual(marked(findAll), [3, 4, 5]);
  await pointer(rowsOf(findAll)[5]!, "pointerup");
  assert.equal(composerAfter(findAll), 5);
  unmount();
});

test("pressing on the code starts no range: text stays selectable and copyable", async () => {
  const { find, findAll, unmount } = await mount(ChangeDiff, { file: FILE });
  const code = rowsOf(findAll)[4]!.querySelector("code")!;
  const down = await pointer(code, "pointerdown");
  assert.equal(down.defaultPrevented, false);
  await pointer(rowsOf(findAll)[5]!.querySelector("code")!, "pointerover");
  await pointer(code, "pointerup");
  assert.deepEqual(marked(findAll), []);
  assert.ok(!find(".diff")!.hasAttribute("data-dragging"));
  assert.equal(composerAfter(findAll), -1);
  unmount();
});

test("another button than the main one starts no drag", async () => {
  const { find, findAll, unmount } = await mount(ChangeDiff, { file: FILE });
  assert.equal((await pointer(plus(findAll, 3), "pointerdown", { button: 2 })).defaultPrevented, false);
  assert.ok(!find(".diff")!.hasAttribute("data-dragging"));
  unmount();
});

test("leaving the diff with the button down cancels the drag and leaves things as they were", async () => {
  const { find, findAll, unmount } = await mount(ChangeDiff, { file: FILE });
  await click(plus(findAll, 1));
  await pointer(plus(findAll, 3), "pointerdown");
  await pointer(rowsOf(findAll)[4]!, "pointerover");
  await pointer(find(".diff")!, "pointerleave");
  assert.ok(!find(".diff")!.hasAttribute("data-dragging"));
  assert.deepEqual(marked(findAll), [1], "the field that was open stays where it was");
  await pointer(rowsOf(findAll)[5]!, "pointerover");
  assert.deepEqual(marked(findAll), [1], "a pointer over the rows no longer extends anything");
  unmount();
});

test("a drag that ends on its own line, then the click of the « + », opens one field, not two", async () => {
  const { findAll, unmount } = await mount(ChangeDiff, { file: FILE });
  await pointer(plus(findAll, 4), "pointerdown");
  await pointer(plus(findAll, 4), "pointerup");
  assert.deepEqual(marked(findAll), [], "one line is the click's business");
  await click(plus(findAll, 4));
  assert.deepEqual(marked(findAll), [4]);
  assert.equal(findAll("[data-test=card-composer]").length, 1);
  await pointer(plus(findAll, 4), "pointerdown");
  await pointer(plus(findAll, 4), "pointerup");
  await click(plus(findAll, 4));
  assert.deepEqual(marked(findAll), [], "the « + » of the open line closes it");
  unmount();
});

test("a sent comment on a range marks its lines, and its note, under the last, says which lines", async () => {
  const { findAll, unmount } = await mount(ChangeDiff, { file: { ...FILE, comments: [sent(), sent({ line: 6, end_line: 6, text: "Une seule.", anchor: "l6" })] } });
  const noted = rowsOf(findAll).flatMap((r, i) => (r.hasAttribute("data-noted") ? [i] : []));
  assert.deepEqual(noted, [3, 4, 5], "only the range marks its lines");
  const notes = findAll("[data-test=card-notes]");
  assert.equal(notes.length, 2, "under line 6 (alone) and line 7 (the end of the range)");
  assert.equal(rowsOf(findAll)[5]!.nextElementSibling!.querySelector("[data-test=card-note-sent]")!.textContent!.includes("5 à 7"), true);
  assert.equal(rowsOf(findAll)[4]!.nextElementSibling!.querySelector("[data-test=card-note-sent]")!.textContent!.includes("lignes"), false, "one line is the one right above");
  unmount();
});

test("a range sent that is no longer whole closes the file, with its lines cited", async () => {
  const gone = sent({ line: 12, end_line: 14, anchor: "a\nb\nc", text: "Disparue." });
  const stale = sent({ outdated: true, text: "Changée." });
  const { findAll, unmount } = await mount(ChangeDiff, { file: { ...FILE, comments: [gone, stale] } });
  const old = findAll("[data-test=card-note-old]");
  assert.equal(old.length, 2);
  assert.match(old[0]!.textContent!, /lignes 12–14/);
  assert.equal(old[0]!.querySelector("code")!.textContent, "a\nb\nc");
  assert.match(old[1]!.textContent!, /lignes 5–7/);
  assert.equal(rowsOf(findAll).some((r) => r.hasAttribute("data-noted")), false, "an outdated comment marks nothing");
  unmount();
});

test("a queued range is marked and noted under its last line; one that is no longer whole in the diff read is told apart", async () => {
  const q = (more = {}) => ({ path: "core/tri.py", line: 5, end_line: 7, side: "new" as const, text: "À envoyer.", ...more });
  const queued = [q(), q({ line: 9, end_line: 11, text: "Trou." }), q({ line: 40, end_line: 41, text: "Hors diff." }), q({ path: "autre.py", text: "Ailleurs." })];
  const { findAll, unmount } = await mount(ChangeDiff, { file: FILE, queued });
  assert.deepEqual(rowsOf(findAll).flatMap((r, i) => (r.hasAttribute("data-noted") ? [i] : [])), [3, 4, 5]);
  assert.match(rowsOf(findAll)[5]!.nextElementSibling!.querySelector("[data-test=card-note-queued]")!.textContent!, /5 à 7/);
  const lost = findAll("[data-test=card-note-lost]");
  assert.deepEqual(lost.map((l) => l.textContent!.match(/lignes \d+–\d+/)![0]), ["lignes 9–11", "lignes 40–41"]);
  assert.equal(findAll("[data-test=card-note-queued]").length, 1, "the other file's comment is not drawn");
  unmount();
});

test("another file starts from nothing", async () => {
  const { findAll, set, unmount } = await mount(ChangeDiff, { file: FILE });
  await click(plus(findAll, 3));
  await click(plus(findAll, 5), true);
  await set({ file: { ...FILE, path: "autre.py" } });
  assert.deepEqual(marked(findAll), []);
  assert.equal(findAll("[data-test=card-composer]").length, 0);
  await click(plus(findAll, 3), true);
  assert.deepEqual(marked(findAll), [3]);
  unmount();
});

test("the head carries the mark of the file, which asks to turn it over", async () => {
  const on = await mount(ChangeDiff, { file: FILE, seen: true });
  const mark = on.find("[data-test=card-diff-seen]") as HTMLButtonElement;
  assert.equal(mark.getAttribute("aria-checked"), "true");
  mark.click();
  assert.deepEqual(on.emitted.act, [[{ seen: "core/tri.py", on: false }]]);
  const off = await mount(ChangeDiff, { file: FILE });
  assert.equal(off.find("[data-test=card-diff-seen]")!.getAttribute("aria-checked"), "false");
});

test("the foot of an unseen file offers « Vu → suivant » or « Vu » when none is left, and emits its act; a seen file has none", async () => {
  const next = await mount(ChangeDiff, { file: FILE, next: { ...FILE, path: "core/b.py" } });
  assert.match(next.find("[data-test=card-diff-next]")!.textContent!, /Vu → suivant/);
  (next.find("[data-test=card-diff-next]") as HTMLButtonElement).click();
  assert.deepEqual(next.emitted.act, [[{ move: { unseen: true } }]]);
  const last = await mount(ChangeDiff, { file: FILE });
  assert.doesNotMatch(last.find("[data-test=card-diff-next]")!.textContent!, /suivant/);
  const seen = await mount(ChangeDiff, { file: FILE, seen: true });
  assert.equal(seen.find("[data-test=card-diff-next]"), null);
});

// The browser's observer, reduced to what the diff asks of it: what it watches and the entries it is told of (the hunks' band, then the end of the file's).
type Entry = { target: Element; isIntersecting: boolean; boundingClientRect: { top: number } };
const observers: FakeObserver[] = [];
class FakeObserver {
  observed: Element[] = [];
  notify: (entries: Entry[]) => void;
  constructor(notify: (entries: Entry[]) => void) { this.notify = notify; observers.push(this); }
  observe(el: Element) { this.observed.push(el); }
  disconnect() { /* nothing is kept */ }
}
const watching = () => { observers.length = 0; (globalThis as Record<string, unknown>).IntersectionObserver = FakeObserver; };
const unwatching = () => { delete (globalThis as Record<string, unknown>).IntersectionObserver; };
// rows: 0 hunk, 1 ctx, 2 add, 3 hunk, 4 add, 5 hunk, 6 add
const HUNKS: CardChange = { ...FILE, rows: [row("hunk", null, null, "@@ -1,2 +1,3 @@"), row("ctx", 1, 1), row("add", null, 2), row("hunk", null, null, "@@ -9,1 +10,2 @@"), row("add", null, 10), row("hunk", null, null, "@@ -20,1 +22,2 @@"), row("add", null, 22)] };
/** Puts an element at `top` in the window (happy-dom lays nothing out). */
const place = (el: Element, top: number) => { el.getBoundingClientRect = () => ({ top }) as DOMRect; };
/** The band's entry for an element now at `top`, which is where it is from then on. */
const at = (target: Element, isIntersecting: boolean, top: number): Entry => { place(target, top); return { target, isIntersecting, boundingClientRect: { top } }; };

test("the head says the hunk being read and the file's rank in the order shown, and lights the hunk's head as the page scrolls", async () => {
  watching();
  try {
    const { find, findAll, emitted, unmount } = await mount(ChangeDiff, { file: HUNKS, rank: { at: 1, of: 3 } });
    assert.match(find("[data-test=card-diff-hunk]")!.textContent!, /1\/3/);
    assert.match(find("[data-test=card-diff-rank]")!.textContent!, /2\/3/);
    const hunks = findAll("[data-kind=hunk]");
    for (const h of hunks) place(h, 10_000);   // below the window
    assert.deepEqual(observers[0]!.observed, hunks, "the hunks' heads are watched, and nothing else");
    assert.deepEqual(findAll("[data-current]"), [hunks[0]]);
    observers[0]!.notify([at(hunks[1]!, true, 80)]);
    await new Promise((r) => setTimeout(r, 0));
    assert.match(find("[data-test=card-diff-hunk]")!.textContent!, /2\/3/);
    assert.deepEqual(findAll("[data-current]"), [hunks[1]]);
    assert.deepEqual(emitted.act, [[{ here: { hunk: 1, past: false, end: false } }]]);
    observers[0]!.notify([at(hunks[1]!, false, -20)]);
    await new Promise((r) => setTimeout(r, 0));
    assert.deepEqual(emitted.act!.at(-1), [{ here: { hunk: 1, past: true, end: false } }]);
    observers[1]!.notify([at(observers[1]!.observed[0]!, true, 600)]);
    await new Promise((r) => setTimeout(r, 0));
    assert.deepEqual(emitted.act!.at(-1), [{ here: { hunk: 2, past: false, end: true } }]);
    unmount();
  } finally { unwatching(); }
});

test("a file with no hunk says a dash, and a file the filter hides says its rank is unknown", async () => {
  const none = await mount(ChangeDiff, { file: { ...FILE, rows: [] }, rank: { at: -1, of: 3 } });
  assert.match(none.find("[data-test=card-diff-hunk]")!.textContent!, /–/);
  assert.match(none.find("[data-test=card-diff-rank]")!.textContent!, /–\/3/);
  assert.deepEqual(none.findAll("[data-current]"), []);
  none.unmount();
  const alone = await mount(ChangeDiff, { file: FILE });
  assert.equal(alone.find("[data-test=card-diff-rank]"), null, "no rank given, none drawn");
  alone.unmount();
});

test("the focus brings its row under the head, each time its sequence number changes, and a row of another file nothing", async () => {
  const brought: Element[] = [];
  const proto = Element.prototype as unknown as { scrollIntoView?: (o?: unknown) => void };
  const before = proto.scrollIntoView;
  proto.scrollIntoView = function (this: Element) { brought.push(this); };
  try {
    const { findAll, set, unmount } = await mount(ChangeDiff, { file: HUNKS, focus: null });
    assert.deepEqual(brought, []);
    await set({ focus: { path: "core/tri.py", row: 3, seq: 1, flash: null } });
    assert.deepEqual(brought, [findAll("[data-test=card-row]")[3]]);
    await set({ focus: { path: "core/tri.py", row: 3, seq: 1, flash: null } });
    assert.equal(brought.length, 1, "the same sequence number: nothing again");
    await set({ focus: { path: "core/tri.py", row: 3, seq: 2, flash: null } });
    assert.equal(brought.length, 2);
    await set({ focus: { path: "elsewhere.py", row: 0, seq: 3, flash: null } });
    assert.equal(brought.length, 2);
    unmount();
  } finally { proto.scrollIntoView = before; }
});

test("the range a comment was reached on is lit with its notes, once: only the file the focus is for, and only when it names a range", async () => {
  const queued = [{ path: "core/tri.py", line: 1, end_line: 2, side: "new" as const, text: "ici" }, { path: "core/tri.py", line: 10, side: "new" as const, text: "là" }];
  const { findAll, find, set, unmount } = await mount(ChangeDiff, { file: HUNKS, queued, focus: null });
  const lit = () => findAll("[data-test=card-row]").flatMap((r, i) => (r.hasAttribute("data-flash") ? [i] : []));
  assert.deepEqual(lit(), []);
  await set({ focus: { path: "core/tri.py", row: 1, seq: 1, flash: { line: 1, end_line: 2, side: "new" } } });
  assert.deepEqual(lit(), [1, 2]);
  const notes = findAll("[data-test=card-note-queued]");
  assert.deepEqual(notes.map((n) => n.hasAttribute("data-flash")), [true, false], "the note of the range, not the other");
  await set({ focus: { path: "core/tri.py", row: 3, seq: 2, flash: null } });
  assert.deepEqual(lit(), []);
  await set({ focus: { path: "elsewhere.py", row: 1, seq: 3, flash: { line: 1, end_line: 2, side: "new" } } });
  assert.deepEqual(lit(), []);
  assert.equal(find("[data-flash]"), null);
  unmount();
});

const PY: CardChange = { ...FILE, rows: [row("hunk", null, null, "@@ -1,2 +1,2 @@"), row("ctx", 1, 1, "def f(x):"), row("del", 2, null, "    return 1"), row("add", null, 2, "    return 2"), row("add", null, 3, "")] };

test("the rows of a .py carry their tokens, and each code says its row's text, an empty one a space", async () => {
  const { findAll, unmount } = await mount(ChangeDiff, { file: PY });
  const rows = rowsOf(findAll);
  assert.deepEqual(rows.map((r) => r.querySelector("code")!.textContent), PY.rows.map((r) => r.text || " "));
  assert.ok(rows[1]!.querySelector("code [data-tok=keyword]"));
  assert.equal(rows[0]!.querySelector("[data-tok]"), null, "the head of a hunk stays raw");
  unmount();
});

test("a pointer over a token goes on with the drag as it does over the row", async () => {
  const { findAll, unmount } = await mount(ChangeDiff, { file: PY });
  await pointer(plus(findAll, 3), "pointerdown");
  await pointer(rowsOf(findAll)[4]!.querySelector("code")!, "pointerover");
  const token = rowsOf(findAll)[3]!.querySelector("[data-tok]")!;
  await pointer(token, "pointerover");
  assert.deepEqual(marked(findAll), [3]);
  unmount();
});

const edge = (findAll: (s: string) => Element[]) => rowsOf(findAll).map((r) => r.getAttribute("data-range"));

test("332:C4 a range is one block: its rows say first, inside or last, and only its two ends show a « + »", async () => {
  const { find, findAll, unmount } = await mount(ChangeDiff, { file: BIG });
  await click(plus(findAll, 10));
  await click(plus(findAll, 14), true);
  assert.deepEqual(edge(findAll).filter(Boolean), ["first", "inside", "inside", "inside", "last"]);
  assert.match(find("[data-test=card-composer] [data-test=review-form-head]")!.textContent!, /10.*14/);
  unmount();
});

test("332:C4 the field's + and − take the range to 10-15 then 10-14, and a button that would break the range is disabled", async () => {
  const { find, findAll, unmount } = await mount(ChangeDiff, { file: BIG });
  await click(plus(findAll, 10));
  await click(plus(findAll, 14), true);
  const span = () => find("[data-test=source-span]")!.textContent;
  await click(find("[data-test=source-grow]")!);
  assert.match(span()!, /10.*15/);
  await click(find("[data-test=source-shrink]")!);
  assert.match(span()!, /10.*14/);
  for (let n = 0; n < 4; n++) await click(find("[data-test=source-shrink]")!);
  assert.ok((find("[data-test=source-shrink]") as HTMLButtonElement).disabled, "one line is the least");
  const last = rowsOf(findAll).length - 1;
  await click(plus(findAll, last));
  assert.ok((find("[data-test=source-grow]") as HTMLButtonElement).disabled, "the end of the file");
  unmount();
});

test("332:C4 a text written in the field is still there after + and −", async () => {
  const { find, findAll, unmount } = await mount(ChangeDiff, { file: BIG });
  await click(plus(findAll, 10));
  await click(plus(findAll, 14), true);
  const field = find("[data-test=card-composer] textarea") as HTMLTextAreaElement;
  field.value = "Ma remarque";
  field.dispatchEvent(new Event("input"));
  await tick();
  await click(find("[data-test=source-grow]")!);
  assert.equal((find("[data-test=card-composer] textarea") as HTMLTextAreaElement).value, "Ma remarque");
  await click(find("[data-test=source-shrink]")!);
  await click(find("[data-test=source-shrink]")!);
  assert.equal((find("[data-test=card-composer] textarea") as HTMLTextAreaElement).value, "Ma remarque");
  unmount();
});

test("332:C5 a press on a line number then the pointer over another row marks the range; a press on the code marks nothing", async () => {
  const { findAll, unmount } = await mount(ChangeDiff, { file: BIG });
  await pointer(rowsOf(findAll)[11]!.querySelector("code")!, "pointerdown");
  assert.deepEqual(marked(findAll), []);
  await pointer(rowsOf(findAll)[10]!.querySelector("[data-side=new]")!, "pointerdown");
  await pointer(rowsOf(findAll)[13]!.querySelector("code")!, "pointerover");
  assert.deepEqual(marked(findAll), [10, 11, 12, 13]);
  await pointer(rowsOf(findAll)[13]!, "pointerup");
  assert.deepEqual(marked(findAll), [10, 11, 12, 13], "a range of several lines stays and opens its field");
  assert.equal(composerAfter(findAll), 13);
  unmount();
});

test("332:C6 a queued note says « En attente » with its menu: Modifier and Supprimer emit its place in the queue; there is no « Mettre en file »", async () => {
  const q = (text: string, path = "core/tri.py") => ({ path, line: 6, side: "new" as const, text });
  const { find, findAll, emitted, unmount } = await mount(ChangeDiff, { file: FILE, queued: [q("Ailleurs", "autre.py"), q("Ici")] });
  const note = find("[data-test=card-note-queued]")!;
  assert.match(note.textContent!, /En attente/);
  assert.ok(note.querySelector("[data-test=review-note-menu]"));
  (find("[data-test=review-note-delete]") as HTMLElement).click();
  assert.deepEqual(emitted.discard, [[1]]);
  (note.querySelector("[data-test=review-note-edit]") as HTMLElement).click();
  await tick();
  const ta = find("[data-test=review-note-editing] textarea") as HTMLTextAreaElement;
  ta.value = "Ici, mieux";
  ta.dispatchEvent(new Event("input"));
  await tick();
  (find("[data-test=review-note-save]") as HTMLElement).click();
  assert.deepEqual(emitted.amend, [[1, "Ici, mieux", []]], "the index is the place in the whole queue");
  await click(plus(findAll, 4));
  assert.ok(!find("[data-test=card-composer]")!.textContent!.includes("Mettre en file"));
  assert.match(find("[data-test=review-form-add]")!.textContent!, /Ajouter à la revue/);
  assert.ok(find("[data-test=review-form-keys]"));
  unmount();
});

const onFile = (more: Partial<CardDiffComment> = {}) => sent({ line: 0, end_line: 0, side: "new", anchor: "", ...more });
const fileButton = (find: (s: string) => Element | null) => find("[data-test=card-diff-head] [data-test=card-file-comment]") as HTMLElement | null;

test("332:C1 the head offers « Commenter le fichier »; a click opens the field just after the head, outside it, and the comment is a line 0", async () => {
  const { find, emitted, unmount } = await mount(ChangeDiff, { file: FILE });
  const button = fileButton(find)!;
  assert.match(button.textContent!, /Commenter le fichier/);
  await click(button);
  const head = find("[data-test=card-diff-head]")!;
  assert.ok(!head.querySelector("[data-test=card-composer]"), "the field is not in the head, whose height J and K read");
  assert.equal(head.nextElementSibling!.querySelector("[data-test=card-composer]") !== null, true, "it is the next sibling of the head");
  assert.match(find("[data-test=review-form-head]")!.textContent!, /fichier/);
  assert.equal(find("[data-test=source-shrink]"), null, "no − nor + on a whole file");
  await type(find, "Trop long");
  assert.deepEqual(emitted.comment, [[{ path: "core/tri.py", line: 0, side: "new", text: "Trop long" }]]);
  assert.equal(find("[data-test=card-composer]"), null, "the field closes once queued");
  unmount();
});

test("332:C1 a queued comment on the file shows « En attente » under the head, and the button counts the file's notes", async () => {
  const queued = [{ path: "core/tri.py", line: 0, side: "new" as const, text: "À revoir" }, { path: "autre.py", line: 0, side: "new" as const, text: "ailleurs" }];
  const { find, findAll, unmount } = await mount(ChangeDiff, { file: FILE, queued });
  const band = find("[data-test=card-diff-head]")!.nextElementSibling!;
  assert.match(band.querySelector("[data-test=card-note-queued]")!.textContent!, /En attente.*À revoir/);
  assert.equal(findAll("[data-test=card-note-queued]").length, 1, "the other file's note is not drawn");
  assert.equal(find("[data-test=card-file-count]")!.textContent!.trim(), "1");
  unmount();
});

test("332:C2 a comment sent on the file is drawn under the head, neither lost nor from an earlier version", async () => {
  const { find, findAll, unmount } = await mount(ChangeDiff, { file: { ...FILE, comments: [onFile({ text: "Le fichier entier" })] } });
  const note = find("[data-test=card-diff-head]")!.nextElementSibling!.querySelector("[data-test=card-note-sent]")!;
  assert.match(note.textContent!, /director.*09\/11 11:00/, "who and when, as every sent note");
  assert.match(note.textContent!, /Le fichier entier/);
  assert.equal(findAll("[data-test=card-note-old]").length, 0);
  assert.equal(find("[data-test=card-notes-old]"), null);
  assert.equal(find("[data-test=card-file-count]")!.textContent!.trim(), "1");
  unmount();
});

test("332:C1 Esc closes the field of the file", async () => {
  const { find, unmount } = await mount(ChangeDiff, { file: FILE });
  await click(fileButton(find)!);
  (find("[data-test=card-composer] textarea") as HTMLElement).dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
  await tick();
  assert.equal(find("[data-test=card-composer]"), null);
  unmount();
});
test("a file read on a pull request the Director chose has its margin: the comment it emits names that pull (card 319)", async () => {
  const { find, findAll, emitted, unmount } = await mount(ChangeDiff, { file: { ...FILE, pull: 7 } });
  assert.ok(plus(findAll, 3), "the margin is open on a chosen pull");
  await click(plus(findAll, 3));
  await type(find, "Sur la sept");
  assert.deepEqual(emitted.comment, [[{ path: "core/tri.py", line: 5, side: "new", text: "Sur la sept", pull: 7 }]]);
  unmount();
});

test("a field left open on a file is closed when the same file is read on another pull request: a comment never leaves for a pull it was not written on (card 319)", async () => {
  const { find, findAll, emitted, set, unmount } = await mount(ChangeDiff, { file: { ...FILE, pull: 7 } });
  await click(plus(findAll, 3));
  assert.ok(find("[data-test=card-composer]"), "the field is open on the pull 7");
  await set({ file: { ...FILE, pull: 8 } });
  assert.equal(find("[data-test=card-composer]"), null, "the field is closed on the pull 8");
  assert.deepEqual(marked(findAll), []);
  assert.equal(emitted.comment, undefined);
  unmount();
});

test("the queued comments drawn under a file are those of its pull: a comment of the pull 7 is not drawn on the default read", async () => {
  const queued = [{ path: "core/tri.py", line: 5, side: "new" as const, text: "sept", pull: 7 }, { path: "core/tri.py", line: 5, side: "new" as const, text: "défaut", pull: 0 }];
  const a = await mount(ChangeDiff, { file: FILE, queued });
  assert.equal(a.findAll("[data-test=card-note-queued]").length, 1);
  assert.match(a.findAll("[data-test=card-note-queued]")[0]!.textContent!, /défaut/);
  a.unmount();
  const b = await mount(ChangeDiff, { file: { ...FILE, pull: 7 }, queued });
  assert.equal(b.findAll("[data-test=card-note-queued]").length, 1);
  assert.match(b.findAll("[data-test=card-note-queued]")[0]!.textContent!, /sept/);
  b.unmount();
});

test("545:C3 a drag over three lines still emits the range once the drag is a shared composable", async () => {
  const { find, findAll, emitted, unmount } = await mount(ChangeDiff, { file: FILE });
  await pointer(plus(findAll, 3), "pointerdown");
  await pointer(rowsOf(findAll)[5]!, "pointerover");
  await pointer(rowsOf(findAll)[5]!, "pointerup");
  await type(find, "Trois");
  assert.deepEqual(emitted.comment, [[{ path: "core/tri.py", line: 5, end_line: 7, side: "new", text: "Trois" }]]);
  unmount();
});
