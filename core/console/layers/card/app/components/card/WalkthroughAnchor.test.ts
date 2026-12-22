import { test } from "node:test";
import assert from "node:assert/strict";
import { h } from "vue";
import { mount } from "../../../../../test/mount.ts";
import { settle } from "../../../../../test/composable.ts";
import WalkthroughAnchor from "./WalkthroughAnchor.vue";

const row = (n: number, kind = "ctx") => ({ kind, old: kind === "add" ? null : n, new: kind === "del" ? null : n, text: `l${n}` });
const hunk = [row(1), row(2), row(3), row(4), row(5), row(6, "add"), row(7)];
const anchor = {
  path: "a.py", side: "new", line: 6, end: 6, state: "rows", rows: [hunk[5]], added: 1, removed: 0, hunk, comments: [],
  parts: [{ gap: 9 }, { fold: [0, 2], unchanged: true }, { row: 3, edge: null }, { row: 4, edge: null }, { row: 5, edge: "only" }, { row: 6, edge: null }, { gap: 4 }],
};
const props = (open: number[] = []) => ({ anchor, commit: "abc1234", open });

test("458:C6 a click on a band asks to unfold it, by its place among the parts", async () => {
  const { find, emitted } = await mount(WalkthroughAnchor, props());
  assert.match(find("[data-test=walk-fold]")!.textContent!, /3/);
  (find("[data-test=walk-fold]") as HTMLElement).click();
  assert.deepEqual(emitted.unfold, [[1]]);
});

test("458:C6 a band unfolded draws its rows, and no longer asks", async () => {
  const { findAll } = await mount(WalkthroughAnchor, props([1]));
  assert.equal(findAll("[data-test=walk-fold]").length, 0);
  assert.equal(findAll("[data-test=walk-row]").length, 7);
});

test("458:C6 a jump is a line with its count and no button", async () => {
  const { findAll } = await mount(WalkthroughAnchor, props());
  const gaps = findAll("[data-test=walk-gap]");
  assert.deepEqual(gaps.map((g) => g.textContent!.match(/\d+/)![0]), ["9", "4"]);
  assert.equal(gaps.some((g) => g.querySelector("button") || g.tagName === "BUTTON"), false);
});

test("458:C6 the anchored rows are boxed, by their own mark: the anchor is no range", async () => {
  const { findAll } = await mount(WalkthroughAnchor, props());
  assert.deepEqual(findAll("[data-test=walk-row]").map((r) => r.getAttribute("data-anchor")), [null, null, "only", null]);
  assert.deepEqual(findAll("[data-test=walk-row]").map((r) => r.getAttribute("data-range")), [null, null, null, null]);
});

test("527:C3 the header of an anchor shows the rank of its file in the step, and is linked when the other side is hovered", async () => {
  const { find, emitted } = await mount(WalkthroughAnchor, { ...props(), rank: 2, linked: true });
  assert.match(find("[data-test=walk-anchor-rank]")!.textContent!, /^2$/);
  assert.equal(find("[data-test=walk-anchor]")!.hasAttribute("data-linked"), true);
  find("[data-test=walk-anchor] header")!.dispatchEvent(new Event("mouseenter"));
  find("[data-test=walk-anchor] header")!.dispatchEvent(new Event("mouseleave"));
  assert.deepEqual(emitted.hover, [[true], [false]]);
});

const tick = () => new Promise((r) => setTimeout(r, 0));
const click = async (el: Element, shiftKey = false) => { el.dispatchEvent(new MouseEvent("click", { bubbles: true, shiftKey, cancelable: true })); await tick(); };
const plusOf = (findAll: (s: string) => Element[], i: number) => findAll("[data-test=walk-row]")[i]!.querySelector("[data-test=card-comment-add]") as HTMLElement;
const typeIn = async (find: (s: string) => Element | null, text: string) => {
  const field = find("[data-test=card-composer] textarea") as HTMLTextAreaElement;
  field.value = text;
  field.dispatchEvent(new Event("input"));
  await tick();
  find("[data-test=card-composer]")!.dispatchEvent(new Event("submit", { cancelable: true }));
  await tick();
};

test("527:C5 the « + » of a row opens a field under it, and adding emits the comment on that line", async () => {
  const { find, findAll, emitted, unmount } = await mount(WalkthroughAnchor, props());
  assert.equal(find("[data-test=card-composer]"), null);
  await click(plusOf(findAll, 2));
  assert.equal(findAll("[data-test=walk-row]")[2]!.nextElementSibling?.querySelector("[data-test=card-composer]") != null, true);
  await typeIn(find, "Pourquoi ?");
  assert.deepEqual(emitted.comment, [[{ path: "a.py", line: 6, side: "new", text: "Pourquoi ?" }]]);
  assert.equal(find("[data-test=card-composer]"), null, "the field closes once queued");
  unmount();
});

test("527:C5 a shift-click on a second « + » of the same side marks the range and emits it with its end_line", async () => {
  const { find, findAll, emitted, unmount } = await mount(WalkthroughAnchor, props());
  await click(plusOf(findAll, 0));
  await click(plusOf(findAll, 3), true);
  assert.deepEqual(findAll("[data-test=walk-row]").map((r) => r.getAttribute("data-range")), ["first", "inside", "inside", "last"]);
  await typeIn(find, "Tout ça");
  assert.deepEqual(emitted.comment, [[{ path: "a.py", line: 4, end_line: 7, side: "new", text: "Tout ça" }]]);
  unmount();
});

test("527:C5 a comment of the queue is drawn under its line, reworded and taken back by its place in the queue; one on another file is not", async () => {
  const queue = [{ path: "b.py", line: 6, side: "new" as const, text: "Ailleurs" }, { path: "a.py", line: 6, side: "new" as const, text: "À envoyer" }];
  const { find, findAll, emitted, unmount } = await mount(WalkthroughAnchor, { ...props(), queue });
  const notes = findAll("[data-test=walk-row]")[2]!.nextElementSibling!;
  assert.match(notes.textContent!, /À envoyer/);
  assert.equal(findAll("[data-test=card-note-queued]").length, 1);
  (find("[data-test=review-note-delete]") as HTMLElement).click();
  assert.deepEqual(emitted.discard, [[1]]);
  unmount();
});

test("527:C5 a comment already sent is drawn under its last line", async () => {
  const comments = [{ text: "Déjà dit", at: "2026-11-09T10:00:00Z", actor: "director", actor_name: "director", line: 5, end_line: 6, side: "new", anchor: "", outdated: false }];
  const { findAll, unmount } = await mount(WalkthroughAnchor, { anchor: { ...anchor, comments }, commit: "abc1234", open: [] });
  assert.match(findAll("[data-test=walk-row]")[2]!.nextElementSibling!.textContent!, /Déjà dit/);
  assert.equal(findAll("[data-test=card-note-sent]").length, 1);
  unmount();
});

test("527:C6 the header of an anchor says its legend, and nothing without one", async () => {
  const { find } = await mount(WalkthroughAnchor, { ...props(), anchor: { ...anchor, legend: "Ce qui change ici." } });
  assert.match(find("[data-test=walk-anchor-legend]")!.textContent!, /Ce qui change ici\./);
  assert.equal((await mount(WalkthroughAnchor, props())).find("[data-test=walk-anchor-legend]"), null);
});

const pointer = async (el: Element, type: string, init: MouseEventInit = {}) => {
  const e = new MouseEvent(type, { bubbles: type !== "pointerleave", cancelable: true, button: 0, ...init });
  el.dispatchEvent(e);
  await tick();
  return e;
};
const rowEls = (findAll: (s: string) => Element[]) => findAll("[data-test=walk-row]");
const edges = (findAll: (s: string) => Element[]) => rowEls(findAll).map((r) => r.getAttribute("data-range"));
const anchors = (findAll: (s: string) => Element[]) => rowEls(findAll).map((r) => r.getAttribute("data-anchor"));
const composerAfter = (findAll: (s: string) => Element[]) => rowEls(findAll).findIndex((r) => r.nextElementSibling?.querySelector("[data-test=card-composer]"));

test("545:C1 a drag from the « + » of a line to another marks the range, opens the field under the last line at the release, and emits end_line", async () => {
  const { find, findAll, emitted, unmount } = await mount(WalkthroughAnchor, props());
  const down = await pointer(plusOf(findAll, 0), "pointerdown");
  assert.equal(down.defaultPrevented, true);
  assert.ok(find("[data-test=walk-anchor-rows]")!.hasAttribute("data-dragging"));
  await pointer(rowEls(findAll)[1]!.querySelector("code")!, "pointerover");
  await pointer(rowEls(findAll)[2]!.querySelector(".diff__n")!, "pointerover");
  assert.deepEqual(edges(findAll), ["first", "inside", "last", null]);
  assert.equal(composerAfter(findAll), -1, "no field while the pointer is down");
  await pointer(rowEls(findAll)[2]!, "pointerup");
  assert.ok(!find("[data-test=walk-anchor-rows]")!.hasAttribute("data-dragging"));
  assert.equal(composerAfter(findAll), 2);
  await typeIn(find, "Glissé");
  assert.deepEqual(emitted.comment, [[{ path: "a.py", line: 4, end_line: 6, side: "new", text: "Glissé" }]]);
  unmount();
});

test("545:C1 a drag starts from a line number too, and pressing on the code starts none", async () => {
  const { find, findAll, unmount } = await mount(WalkthroughAnchor, props());
  assert.equal((await pointer(rowEls(findAll)[0]!.querySelector("code")!, "pointerdown")).defaultPrevented, false);
  assert.ok(!find("[data-test=walk-anchor-rows]")!.hasAttribute("data-dragging"));
  await pointer(rowEls(findAll)[1]!.querySelector("[data-side=new]")!, "pointerdown");
  await pointer(rowEls(findAll)[3]!, "pointerover");
  await pointer(rowEls(findAll)[3]!, "pointerup");
  assert.deepEqual(edges(findAll), [null, "first", "inside", "last"]);
  unmount();
});

test("545:C2 a drag over a fold, a jump or a hunk row of another side stops at the last whole range; leaving the anchor puts back what was before", async () => {
  const { findAll, find, unmount } = await mount(WalkthroughAnchor, props());
  await pointer(plusOf(findAll, 1), "pointerdown");
  await pointer(rowEls(findAll)[2]!, "pointerover");
  await pointer(find("[data-test=walk-gap]")!, "pointerover");
  await pointer(find("[data-test=walk-fold]")!, "pointerover");
  assert.deepEqual(edges(findAll), [null, "first", "last", null]);
  await pointer(find("[data-test=walk-anchor-rows]")!, "pointerleave");
  assert.deepEqual(edges(findAll), [null, null, null, null]);
  assert.deepEqual(anchors(findAll), [null, null, "only", null]);
  assert.ok(!find("[data-test=walk-anchor-rows]")!.hasAttribute("data-dragging"));
  unmount();
});

test("545:C2 the shift-click still marks the range", async () => {
  const { findAll, unmount } = await mount(WalkthroughAnchor, props());
  await click(plusOf(findAll, 0));
  await click(plusOf(findAll, 2), true);
  assert.deepEqual(edges(findAll), ["first", "inside", "last", null]);
  unmount();
});

test("547:C4 a row both anchored and selected carries both marks, and the anchor of the others stays", async () => {
  const { findAll, unmount } = await mount(WalkthroughAnchor, props());
  await click(plusOf(findAll, 1));
  await click(plusOf(findAll, 3), true);
  assert.deepEqual(edges(findAll), [null, "first", "inside", "last"]);
  assert.deepEqual(anchors(findAll), [null, null, "only", null]);
  unmount();
});

test("548:C1 the slot `ask` is drawn under the field only while it is open, with its range and the text written so far", async () => {
  const seen: Record<string, unknown>[] = [];
  const slots = { ask: (p: Record<string, unknown>) => { seen.push(p); return h("i", { "data-test": "slot-ask" }); } };
  const { find, findAll, unmount } = await mount(WalkthroughAnchor, props(), slots as never);
  assert.equal(find("[data-test=slot-ask]"), null, "nothing while no field is open");
  (findAll("[data-test=card-comment-add]")[0] as HTMLElement).click();
  await settle();
  assert.ok(find("[data-test=card-composer]")!.compareDocumentPosition(find("[data-test=slot-ask]")!) & Node.DOCUMENT_POSITION_FOLLOWING, "under the field");
  const last = seen.at(-1)!;
  assert.deepEqual({ path: last.path, side: last.side, text: last.text, typed: typeof last.done }, { path: "a.py", side: "new", text: "", typed: "function" });
  assert.equal(last.line, last.end);
  (last.done as () => void)();
  await settle();
  assert.equal(find("[data-test=slot-ask]"), null, "`done` closes the field and the slot with it");
  unmount();
});

test("624 the header ends with the place in the step, as text and as a button back to the list", async () => {
  const { find, emitted } = await mount(WalkthroughAnchor, { ...props(), place: { at: 7, of: 18 } });
  const [text, button] = [find("span.card-walk__at")!, find("button.card-walk__at") as HTMLButtonElement];
  assert.equal(text.textContent!.trim(), "7/18");
  assert.equal(text.getAttribute("title"), "Morceau 7 sur 18");
  assert.equal(button.textContent!.trim(), "7/18");
  assert.equal(button.getAttribute("aria-label"), "Morceau 7 sur 18, revenir à la liste");
  button.click();
  assert.equal(emitted.list?.length, 1);
});

test("624 a step of one anchor has no place in its header", async () => {
  assert.equal((await mount(WalkthroughAnchor, props())).find(".card-walk__at"), null);
});

test("624 the path reads whole, its folder and its name apart, with or without a folder", async () => {
  for (const [path, parts] of [["core/console/a.py", ["core/console/", "a.py"]], ["a.py", ["", "a.py"]]] as const) {
    const { find } = await mount(WalkthroughAnchor, { ...props(), anchor: { ...anchor, path } });
    const b = find("[data-test=walk-anchor-path]")!;
    assert.equal(b.textContent, path);
    assert.deepEqual([...b.querySelectorAll("span")].map((s) => s.textContent), parts);
  }
});
