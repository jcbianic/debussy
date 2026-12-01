import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { CloneBranch, CloneTree } from "../../utils/cardClone.ts";
import CloneGraph from "./CloneGraph.vue";

const branch = (name: string, extra: Partial<CloneBranch> = {}): CloneBranch => ({ name, side: "rest", current: false, commit: "abc1234", subject: "x", committed_at: "", ahead: 2, behind: 3, upstream: `origin/${name}`, gone: false, unpushed: 0, worktree: "", state: null, ...extra });
const state = { path: "/w/a", answered: true, missing: false, modified: 2, conflict: false, operation: "" as const };
const tree = (branches: CloneBranch[], extra: Partial<CloneTree> = {}) => ({ board: "b", state: "read", trunk: "next", head: "25b9a7d", branches, others: [], detached: [], at_work: 1, at_rest: 1, root: null, ...extra }) as unknown as CloneTree;
const props = (t: CloneTree, extra = {}) => ({ tree: t, narrow: false, width: 1000, ...extra });
const bs = [branch("work-a", { side: "work", worktree: "/w/a", state, unpushed: 1 }), branch("rest-b", { unpushed: 0 })];

test("no stroke is written in the markup: the colours are the CSS's", async () => {
  const { find } = await mount(CloneGraph, props(tree(bs)));
  assert.doesNotMatch(find("svg")!.outerHTML, /\sstroke=|\sfill=/);
});

test("the two headers take the counts of their whole side, drawn or not", async () => {
  const { find } = await mount(CloneGraph, props(tree(bs, { at_work: 190, at_rest: 57 })));
  assert.equal(find("[data-test=clone-count-work]")!.textContent, "190");
  assert.equal(find("[data-test=clone-count-rest]")!.textContent, "57");
});

test("a leaf says its name, its distances, its unpushed commits and its worktree with its state", async () => {
  const { findAll } = await mount(CloneGraph, props(tree(bs)));
  const [a, b] = findAll("[data-test=clone-leaf]");
  assert.match(a!.textContent!, /work-a/);
  assert.equal(a!.querySelector("[data-test=clone-ahead]")!.textContent, "↑2");
  assert.equal(a!.querySelector("[data-test=clone-behind]")!.textContent, "↓3");
  assert.equal(a!.querySelector("[data-test=clone-unpushed]")!.textContent, "⇡1");
  assert.match(a!.querySelector("[data-test=clone-leaf-worktree]")!.textContent!, /●.*a/s);
  assert.equal(b!.querySelector("[data-test=clone-leaf-worktree]"), null);
});

test("a deleted upstream and a missing one are marked apart", async () => {
  const { findAll } = await mount(CloneGraph, props(tree([branch("g", { gone: true }), branch("n", { upstream: "" })])));
  const [g, n] = findAll("[data-test=clone-leaf]");
  assert.ok(g!.querySelector("[data-test=clone-gone]"));
  assert.ok(n!.querySelector("[data-test=clone-noupstream]"));
});

test("the others stand at the foot, each side with its count", async () => {
  const o = [branch("o1"), branch("o2", { side: "work" }), branch("o3")];
  const { find } = await mount(CloneGraph, props(tree(bs, { others: o })));
  assert.match(find("[data-test=clone-foot-rest]")!.textContent!, /2 autres/);
  assert.match(find("[data-test=clone-foot-work]")!.textContent!, /1 autres/);
});

test("clicking a leaf selects its branch", async () => {
  const { find, emitted } = await mount(CloneGraph, props(tree(bs)));
  (find("[data-test=clone-leaf]") as HTMLElement).click();
  assert.deepEqual(emitted.select, [["work-a"]]);
});

test("a long run of commits is « +k » and a far fork is elided", async () => {
  const { find, findAll } = await mount(CloneGraph, props(tree([branch("long", { side: "work", ahead: 9, behind: 1305 })])));
  assert.equal(find("[data-test=clone-more]")!.textContent, "+4");
  assert.equal(findAll("[data-test=clone-dot]").length, 5);
  assert.match(find("[data-test=clone-elision]")!.textContent!, /…/);
});
