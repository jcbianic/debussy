import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import WalkthroughAnchor from "./WalkthroughAnchor.vue";

const row = (n: number, kind = "ctx") => ({ kind, old: kind === "add" ? null : n, new: kind === "del" ? null : n, text: `l${n}` });
const hunk = [row(1), row(2), row(3), row(4), row(5), row(6, "add"), row(7)];
const anchor = {
  path: "a.py", side: "new", line: 6, end: 6, state: "rows", rows: [hunk[5]], added: 1, removed: 0, hunk,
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

test("458:C6 the anchored rows are boxed like a range of the Diff tab", async () => {
  const { findAll } = await mount(WalkthroughAnchor, props());
  assert.deepEqual(findAll("[data-test=walk-row]").map((r) => r.getAttribute("data-range")), [null, null, "only", null]);
});

test("527:C3 the header of an anchor shows the rank of its file in the step, and is linked when the other side is hovered", async () => {
  const { find, emitted } = await mount(WalkthroughAnchor, { ...props(), rank: 2, linked: true });
  assert.match(find("[data-test=walk-anchor-rank]")!.textContent!, /^2$/);
  assert.equal(find("[data-test=walk-anchor]")!.hasAttribute("data-linked"), true);
  find("[data-test=walk-anchor] header")!.dispatchEvent(new Event("mouseenter"));
  find("[data-test=walk-anchor] header")!.dispatchEvent(new Event("mouseleave"));
  assert.deepEqual(emitted.hover, [[true], [false]]);
});
