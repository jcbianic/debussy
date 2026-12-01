import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { CloneBranch, CloneTree } from "../../utils/cardClone.ts";
import CloneGraph from "./CloneGraph.vue";

const branch = (name: string, extra: Partial<CloneBranch> = {}): CloneBranch => ({ name, side: "rest", current: false, commit: "abc1234", subject: "x", committed_at: "", ahead: 2, behind: 3, upstream: `origin/${name}`, gone: false, unpushed: 0, worktree: "", state: null, card: 0, card_title: "", pull_url: "", sessions: [], ...extra });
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

const session = (id: string, status: string, label = id) => ({ id, name: id, label, status, archived: false });

test("a branch's card is a pill that leads to its page, and each live session a link of its own", async () => {
  const tied = branch("card-7-x", { side: "work", card: 7, card_title: "Faire x", sessions: [session("s1", "running", "Ravel"), session("s2", "held", "Bach")] as never });
  const { findAll } = await mount(CloneGraph, props(tree([tied, branch("plain")])));
  const [leaf, plain] = findAll("[data-test=clone-leaf]");
  assert.equal(leaf!.querySelector("[data-test=clone-card]")!.getAttribute("href"), "/cards/7");
  assert.equal(leaf!.querySelector("[data-test=clone-card]")!.textContent, "#7");
  assert.deepEqual([...leaf!.querySelectorAll("[data-test=clone-session] a")].map((a) => a.getAttribute("href")), ["/observability/sessions/s1", "/observability/sessions/s2"]);
  assert.equal(plain!.querySelector("[data-test=clone-leaf-card]"), null);
  assert.deepEqual(findAll("[data-test=clone-lane]").map((l) => l.classList.contains("clone-lane--live")).sort(), [false, true]);
});

test("a branch whose sessions are all held is amber, and a click on the card does not select the branch", async () => {
  const tied = branch("h", { side: "work", card: 3, sessions: [session("s1", "held")] as never });
  const { find, emitted } = await mount(CloneGraph, props(tree([tied])));
  assert.ok(find("[data-test=clone-lane]")!.classList.contains("clone-lane--held"));
  (find("[data-test=clone-card]") as HTMLElement).click();
  assert.deepEqual(emitted.select ?? [], []);
});
